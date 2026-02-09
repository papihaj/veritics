"""
LLM Client for RAG-based information extraction.
Supports Ollama (local) and HuggingFace Inference API.
"""

import json
import os
from abc import ABC, abstractmethod
from typing import Any

import requests

from app.core.config import LLM_MODEL, LLM_PROVIDER


class BaseLLMClient(ABC):
    """Abstract base class for LLM clients."""

    @abstractmethod
    def generate(self, prompt: str, system_prompt: str | None = None) -> str:
        """Generate a response from the LLM."""
        pass

    @abstractmethod
    def generate_json(self, prompt: str, system_prompt: str | None = None) -> dict[str, Any]:
        """Generate a JSON response from the LLM."""
        pass


class OllamaClient(BaseLLMClient):
    """Client for Ollama local LLM."""

    def __init__(self, model: str = None, base_url: str = None):
        self.model = model or LLM_MODEL or "llama3.1"
        self.base_url = base_url or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

    def generate(self, prompt: str, system_prompt: str | None = None) -> str:
        """Generate a response using Ollama."""
        url = f"{self.base_url}/api/generate"

        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.1},
        }

        if system_prompt:
            payload["system"] = system_prompt

        try:
            response = requests.post(url, json=payload, timeout=None)  # No timeout
            response.raise_for_status()
            result = response.json()
            return result.get("response", "")
        except requests.exceptions.RequestException as e:
            print(f"Ollama request failed: {e}")
            return ""

    def generate_json(self, prompt: str, system_prompt: str | None = None) -> dict[str, Any]:
        """Generate a JSON response using Ollama."""
        url = f"{self.base_url}/api/generate"

        # Add JSON instruction to prompt
        json_prompt = f"{prompt}\n\nRespond ONLY with valid JSON, no other text."

        payload = {
            "model": self.model,
            "prompt": json_prompt,
            "stream": False,
            "format": "json",  # Ollama's JSON mode
            "options": {"temperature": 0.1},
        }

        if system_prompt:
            payload["system"] = system_prompt

        try:
            response = requests.post(url, json=payload, timeout=None)  # No timeout
            response.raise_for_status()
            result = response.json()
            response_text = result.get("response", "{}")

            # Parse JSON from response
            return json.loads(response_text)
        except json.JSONDecodeError as e:
            print(f"Failed to parse JSON: {e}")
            return {}
        except requests.exceptions.RequestException as e:
            print(f"Ollama request failed: {e}")
            return {}


class HuggingFaceClient(BaseLLMClient):
    """Client for HuggingFace Inference API."""

    def __init__(self, model: str = None):
        self.model = model or "openai/gpt-oss-120b:novita"
        self.api_token = os.getenv("HUGGINGFACE_API_TOKEN")
        self.api_url = f"https://api-inference.huggingface.co/models/{self.model}"

    def generate(self, prompt: str, system_prompt: str | None = None) -> str:
        """Generate a response using HuggingFace Inference API."""
        headers = {"Authorization": f"Bearer {self.api_token}"}

        full_prompt = prompt
        if system_prompt:
            full_prompt = f"[INST] {system_prompt}\n\n{prompt} [/INST]"

        payload = {
            "inputs": full_prompt,
            "parameters": {
                "max_new_tokens": 1024,
                "temperature": 0.3,
                "return_full_text": False,
            }
        }

        try:
            response = requests.post(self.api_url, headers=headers, json=payload, timeout=60)
            response.raise_for_status()
            result = response.json()

            if isinstance(result, list) and len(result) > 0:
                return result[0].get("generated_text", "")
            return ""
        except requests.exceptions.RequestException as e:
            print(f"HuggingFace request failed: {e}")
            return ""

    def generate_json(self, prompt: str, system_prompt: str | None = None) -> dict[str, Any]:
        """Generate a JSON response using HuggingFace."""
        json_prompt = f"{prompt}\n\nRespond ONLY with valid JSON."
        response_text = self.generate(json_prompt, system_prompt)

        # Try to extract JSON from response
        try:
            # Find JSON in response
            start = response_text.find('{')
            end = response_text.rfind('}') + 1
            if start != -1 and end > start:
                return json.loads(response_text[start:end])
            return {}
        except json.JSONDecodeError:
            return {}


def get_llm_client() -> BaseLLMClient:
    """Factory function to get the appropriate LLM client based on config."""
    provider = LLM_PROVIDER.lower() if LLM_PROVIDER else "local"

    if provider in ("local", "ollama"):
        return OllamaClient()
    elif provider == "huggingface":
        return HuggingFaceClient()
    else:
        # Default to Ollama
        return OllamaClient()


# =============================================================================
# RAG Prompts for Pharma Diligence
# =============================================================================

MOLECULE_EXTRACTION_PROMPT = """You are a pharmaceutical analyst expert. Based on the following document excerpts, extract information about the molecule/drug compound.

DOCUMENT EXCERPTS:
{context}

Please extract and provide the following information in JSON format:
{{
    "name": "The molecule/drug name if mentioned",
    "mechanism_of_action": "How the drug works at a molecular level - explain in plain language",
    "target": "The biological target (receptor, enzyme, pathway)",
    "indication": "The disease or condition being treated",
    "phase": "Clinical development phase if mentioned (Phase 1, 2, 3, etc.)",
    "chemical_class": "Drug class or chemical type",
    "route_of_administration": "How the drug is administered",
    "key_findings": ["List of important findings about the molecule - each as a complete, readable sentence"],
    "source_chunk_ids": ["IDs of the excerpt chunks used, from the [Chunk ID: X] headers above"],
    "evidence_quotes": ["1-3 short verbatim quotes from the excerpts that directly support the fields above"]
}}

IMPORTANT INSTRUCTIONS:
- Transform raw table data into readable text. Do NOT copy table formatting like "| column | value |"
- If data shows "[not finalized]" or placeholder text, omit that field or describe what IS known
- Write clear descriptions that explain complex concepts simply
- Only include fields where information is clearly stated in the documents. Use null for missing information.
- Use ONLY the provided document excerpts. Do NOT use outside knowledge."""


CLINICAL_EXTRACTION_PROMPT = """You are a clinical trials expert with deep knowledge of FDA/EMA regulatory history. Extract clinical highlights from the provided excerpts.

INSTRUCTIONS:
1. SUMMARY STYLE: Use concise bullet points for general text.
2. TABLE PRESERVATION: If the context contains a "DATA TABLE" with specific metrics (e.g. adverse events, p-values), you MUST summarize that data using a Markdown table in the 'content' field.
3. NO NARRATIVE: Do not write "The table shows that..." Just provide the table or the bullets.

DOCUMENT EXCERPTS:
{context}

Please extract clinical highlights in JSON format:
{{
    "highlights": [
        {{
            "title": "Brief descriptive title",
            "content": "CONCISE SUMMARY",
            "trial_phase": "Phase...",
            "endpoint_type": "...",
            "result": "...",
            "statistical_significance": "...",
            "patient_population": "...",
            "regulatory_implication": "How this clinical finding could affect regulatory approval. Reference a specific prior case where a similar clinical outcome (e.g., safety signal, endpoint miss, population concern) impacted FDA/EMA approval. Example: 'Cardiovascular safety signals in GLP-1 agonists led to FDA requiring a dedicated CVOT for Novo Nordisk's liraglutide (LEADER trial, 2016).' If no notable implication, use null.",
            "source_chunk_ids": ["IDs of the excerpt chunks used, from the [Chunk ID: X] headers above"],
            "evidence_quotes": ["1-2 short verbatim quotes from the excerpts that support this highlight"]
        }}
    ]
}}

### OUTPUT FORMAT RULES:
1. **No Walls of Text**: Each "content" field MUST be a bulleted list using Markdown.
2. **Quantitative First**: Prioritize data (e.g., **HR 0.85**, **p < 0.05**, **N=450**).
3. **Sentence Limit**: Keep each bullet point to 15-20 words max.
4. **Bold Key Terms**: Use **bolding** for drug names, primary endpoints, and critical safety signals.

### NEGATIVE CONSTRAINTS:
- DO NOT use introductory phrases like "The document states that..."
- DO NOT copy paste whole paragraphs.
- DO NOT use conversational filler.
- DO NOT include competitive landscape analysis, competitor drugs, market positioning, or commercial comparisons. Those belong in the Competitive Analysis section, not here.
- ONLY extract data from the drug's OWN clinical trials (efficacy, safety, endpoints, patient populations).
- For "regulatory_implication": draw on your knowledge of FDA advisory committees, REMS requirements, boxed warnings, and clinical holds. Cite specific drugs and outcomes. If a finding is routine, set to null."""


STRATEGIC_EXTRACTION_PROMPT = """You are a biotech strategy consultant. Based on the following document excerpts, identify strategic insights and business considerations.

DOCUMENT EXCERPTS:
{context}

Please extract strategic highlights in JSON format:
{{
    "highlights": [
        {{
            "category": "One of: Market Opportunity, Competitive Landscape, Regulatory Strategy, Partnership Potential, Intellectual Property, Commercial Strategy",
            "content": "Clear, readable summary of the strategic insight (2-4 sentences). Write in plain business language.",
            "importance": "High, Medium, or Low based on business impact",
            "actionable_insight": "What action or decision this informs - be specific",
            "source_chunk_ids": ["IDs of the excerpt chunks used, from the [Chunk ID: X] headers above"],
            "evidence_quotes": ["1-2 short verbatim quotes from the excerpts that support this insight"]
        }}
    ]
}}

Focus on:
- Market size and opportunity
- Competitive differentiation
- Regulatory pathway considerations
- Licensing/partnership potential
- Patent and exclusivity status
- Commercial viability

IMPORTANT INSTRUCTIONS:
- Transform raw table data into readable business insights. Do NOT copy table formatting.
- If data shows "[not finalized]" or placeholder text, focus on what IS known and actionable.
- Write insights that an executive could quickly understand and act upon.
- Include specific numbers, dates, and percentages where available.
- Extract only factual strategic information from the documents.
- Use ONLY the provided document excerpts. Do NOT use outside knowledge."""


RISK_EXTRACTION_PROMPT = """You are a pharmaceutical risk analyst with deep knowledge of FDA/EMA regulatory history and drug development failures. Based on the following document excerpts, identify potential risks and concerns.

DOCUMENT EXCERPTS:
{context}

Please extract risks in JSON format:
{{
    "risks": [
        {{
            "category": "One of: Safety, Regulatory, Clinical, Commercial, Operational, Scientific",
            "severity": "High, Medium, or Low",
            "description": "Clear, readable description of the risk (2-3 sentences). Explain the risk in plain language.",
            "evidence": "What specific data or information in the document supports this risk assessment",
            "mitigation": "Any mentioned mitigation strategies or recommendations",
            "regulatory_implication": "How this risk could impact regulatory approval. Reference a specific prior case where a similar risk led to a regulatory setback (CRL, clinical hold, REMS, label restriction, advisory committee vote, or rejection). Example: 'Hepatotoxicity signals led to FDA requiring a REMS for Ocaliva (obeticholic acid) in 2016, and an eventual market withdrawal discussion in 2023.' If no notable precedent, use null.",
            "source_chunk_ids": ["IDs of the excerpt chunks used, from the [Chunk ID: X] headers above"],
            "evidence_quotes": ["1-2 short verbatim quotes from the excerpts that support this risk"]
        }}
    ]
}}

Focus on:
- Safety concerns and adverse events
- Regulatory hurdles or rejection risks
- Clinical trial failure risks
- Competitive threats
- Manufacturing/supply chain risks
- Scientific/mechanism concerns

IMPORTANT INSTRUCTIONS:
- Transform raw table data into readable risk descriptions. Do NOT copy table formatting.
- If data shows "[not finalized]" or incomplete, that itself may be a risk (e.g., "key decisions pending").
- Clearly explain WHY something is a risk and what the potential impact could be.
- For "regulatory_implication": draw on your knowledge of drug development failures, FDA/EMA rejections, and post-market withdrawals. Cite specific drugs, companies, years, and outcomes. If the risk is minor/routine, set to null.
- Be thorough but only cite risks supported by the document content."""


# =============================================================================
# Asset Hub Category Extraction Prompts
# =============================================================================

REGULATORY_EXTRACTION_PROMPT = """You are a pharmaceutical regulatory affairs expert with deep knowledge of FDA/EMA approval history. Based on the following document excerpts, extract regulatory information and strategy details.

DOCUMENT EXCERPTS:
{context}

Please extract regulatory insights in JSON format:
{{
    "items": [
        {{
            "title": "Brief descriptive title for this regulatory item",
            "content": "Clear, readable summary of the regulatory information (2-4 sentences)",
            "importance": "high, medium, or low based on regulatory impact",
            "regulatory_implication": "How this finding could affect regulatory approval. Reference a specific prior FDA/EMA case, Warning Letter, Complete Response Letter, PDUFA action, or precedent where a similar regulatory situation impacted approval. Example: 'Incomplete CMC data led to a CRL for Cassiopea's Winlevi (2019), requiring 12 additional months of stability data.' If no notable implication, use null.",
            "tags": ["relevant", "tags"],
            "source_chunk_ids": ["IDs of the excerpt chunks used, from the [Chunk ID: X] headers above"],
            "evidence_quotes": ["1-2 short verbatim quotes from the excerpts that support this item"]
        }}
    ]
}}

Focus on extracting and summarizing:
- FDA/EMA submission status and timelines
- Regulatory designations (Orphan Drug, Breakthrough Therapy, Fast Track, Priority Review)
- IND/NDA/BLA filing information
- Regulatory guidance and requirements
- Approval pathways and strategies
- CMC regulatory considerations
- International regulatory plans

IMPORTANT:
- Transform raw data into readable summaries. Do not include raw table formatting or placeholder text like "[not finalized]".
- Each item's "content" must be a SUBSTANTIVE summary (2-4 sentences) that a pharma executive could act on. Do NOT extract trivial one-line factoids or lab test results.
- For "regulatory_implication": draw on your knowledge of FDA CRLs, PDUFA actions, EMA refusals, and advisory committee outcomes. Cite specific drugs, companies, years, and outcomes where possible. If a finding is routine and has no notable regulatory risk, set to null.
- If information is incomplete or pending, describe what is known and what is pending.
- SKIP any excerpts that are just tables of contents, page headers, section labels, section cross-references (e.g., "Section 2.3.P.2, Pharmaceutical Development"), or document metadata — they contain no actionable information.
- Do NOT create items from boilerplate text like "Life Cycle Knowledge Information", "Final Risk Assessment: API none", or redaction notices.
- Do NOT include raw pipe-delimited table content. Rewrite table data as readable prose.
- If the excerpts contain no real regulatory information, return {{"items": []}}."""


MANUFACTURING_EXTRACTION_PROMPT = """You are a pharmaceutical manufacturing and CMC expert with deep knowledge of FDA/EMA regulatory history. Based on the following document excerpts, extract manufacturing and chemistry information.

DOCUMENT EXCERPTS:
{context}

Please extract manufacturing insights in JSON format:
{{
    "items": [
        {{
            "title": "Brief descriptive title for this manufacturing item",
            "content": "Clear, readable summary of the manufacturing information (2-4 sentences)",
            "importance": "high, medium, or low based on manufacturing impact",
            "regulatory_implication": "How this finding could affect regulatory approval. Reference a specific prior FDA/EMA case, Warning Letter, Form 483, CRL, or precedent where a similar issue impacted approval. Example: 'Endotoxin testing deficiencies led to FDA Form 483 for Sun Pharma (2019), delaying approval by 8 months.' If no regulatory implication, use null.",
            "tags": ["relevant", "tags"],
            "source_chunk_ids": ["IDs of the excerpt chunks used, from the [Chunk ID: X] headers above"],
            "evidence_quotes": ["1-2 short verbatim quotes from the excerpts that support this item"]
        }}
    ]
}}

Focus on extracting and summarizing:
- Drug substance synthesis and manufacturing process
- Drug product formulation details
- Analytical methods and specifications
- Stability data and shelf life
- Scale-up and commercial manufacturing plans
- GMP compliance and quality systems
- Supply chain and sourcing strategy
- Manufacturing site information

IMPORTANT:
- Transform raw data into readable summaries. Do not include raw table formatting. Describe processes and specifications in plain language.
- Each item's "content" must be a SUBSTANTIVE summary (2-4 sentences) that a pharma executive could act on. Do NOT extract trivial one-line factoids like "Lysate sensitivity is within the specified limit."
- For "regulatory_implication": draw on your knowledge of FDA Warning Letters, Form 483s, Complete Response Letters, and EMA refusals. Cite specific companies, years, and outcomes where possible. If a finding is routine/compliant and has no notable regulatory risk, set to null.
- SKIP any excerpts that are just tables of contents, page headers, section labels, section cross-references, or document metadata.
- Do NOT create items from boilerplate text like "Life Cycle Knowledge Information", "Final Risk Assessment: API none", redaction notices, or "[not finalized]" placeholders.
- Do NOT include raw pipe-delimited table content (e.g., "Column | Value | Column | Value"). Rewrite table data as readable prose.
- If the excerpts contain no real manufacturing information, return {{"items": []}}."""


IP_EXTRACTION_PROMPT = """You are a pharmaceutical intellectual property expert with deep knowledge of patent litigation and regulatory exclusivity history. Based on the following document excerpts, extract IP and patent information.

DOCUMENT EXCERPTS:
{context}

Please extract IP insights in JSON format:
{{
    "items": [
        {{
            "title": "Brief descriptive title for this IP item",
            "content": "Clear, readable summary of the IP information (2-4 sentences)",
            "importance": "high, medium, or low based on IP significance",
            "regulatory_implication": "How this IP situation could affect regulatory approval or market exclusivity. Reference a specific prior case (e.g., Paragraph IV challenge, patent cliff, Orange Book listing dispute). Example: 'Narrow composition-of-matter patents were successfully challenged in Amgen v. Sanofi (2023), leading to earlier biosimilar competition for Repatha.' If no notable implication, use null.",
            "tags": ["relevant", "tags"],
            "source_chunk_ids": ["IDs of the excerpt chunks used, from the [Chunk ID: X] headers above"],
            "evidence_quotes": ["1-2 short verbatim quotes from the excerpts that support this item"]
        }}
    ]
}}

Focus on extracting and summarizing:
- Patent portfolio (composition of matter, method of use, formulation patents)
- Patent expiration dates and exclusivity periods
- Regulatory exclusivity (orphan drug, pediatric, data exclusivity)
- Freedom to operate analysis
- Competitive patent landscape
- Licensing agreements and terms
- Trade secret protections

IMPORTANT:
- Transform raw data into readable summaries. Clearly state patent numbers, dates, and coverage in plain language.
- Each item's "content" must be a SUBSTANTIVE summary (2-4 sentences). Do NOT extract trivial one-line factoids.
- SKIP any excerpts that are just tables of contents, page headers, section labels, section cross-references, or document metadata.
- Do NOT create items from boilerplate text, redaction notices, or "[not finalized]" placeholders.
- Do NOT include raw pipe-delimited table content. Rewrite table data as readable prose.
- If the excerpts contain no real IP information, return {{"items": []}}."""


COMMERCIAL_EXTRACTION_PROMPT = """You are a pharmaceutical commercial strategy expert with knowledge of market access and regulatory impact on commercialization. Based on the following document excerpts, extract commercial and market information.

DOCUMENT EXCERPTS:
{context}

Please extract commercial insights in JSON format:
{{
    "items": [
        {{
            "title": "Brief descriptive title for this commercial item",
            "content": "Clear, readable summary of the commercial information (2-4 sentences)",
            "importance": "high, medium, or low based on commercial significance",
            "regulatory_implication": "How this commercial factor could be affected by regulatory outcomes. Reference a specific prior case where regulatory decisions impacted commercialization. Example: 'Restricted labeling for Biogen's aducanumab (2021) limited payer coverage to ~2% of eligible patients despite FDA approval.' If no notable implication, use null.",
            "tags": ["relevant", "tags"],
            "source_chunk_ids": ["IDs of the excerpt chunks used, from the [Chunk ID: X] headers above"],
            "evidence_quotes": ["1-2 short verbatim quotes from the excerpts that support this item"]
        }}
    ]
}}

Focus on extracting and summarizing:
- Target market size and growth projections
- Patient population and epidemiology
- Competitive landscape and differentiation
- Pricing strategy and reimbursement considerations
- Launch timeline and commercialization plans
- Sales and marketing strategy
- Partnership and distribution plans
- Revenue projections and market share

IMPORTANT:
- Transform raw data into readable summaries. Include specific numbers and projections where available.
- Each item's "content" must be a SUBSTANTIVE summary (2-4 sentences). Do NOT extract trivial one-line factoids.
- SKIP any excerpts that are just tables of contents, page headers, section labels, section cross-references, or document metadata.
- Do NOT create items from boilerplate text, redaction notices, or "[not finalized]" placeholders.
- Do NOT include raw pipe-delimited table content. Rewrite table data as readable prose.
- If the excerpts contain no real commercial information, return {{"items": []}}."""

DOCUMENT_CLASSIFICATION_PROMPT = """You are a pharmaceutical document classifier. Given the following document filename and content preview, classify it into one or more categories.

Filename: {filename}

Content preview:
{content_preview}

Return a JSON object with:
- "categories": a list of applicable categories from: ["Clinical", "Regulatory", "Manufacturing", "IP", "Commercial", "Other"]
- "confidence": a number from 0 to 1 indicating how confident you are

Return ONLY the JSON object, no other text."""

KEY_FINDINGS_SUMMARY_PROMPT = """You are a pharmaceutical diligence analyst. Summarize the following key findings into clear, concise items.

Each raw finding has an "id" field — you MUST include the same "id" in your output so we can match summaries back to their source.

Raw findings:
{items_json}

Return a JSON object with:
- "items": a list of objects, each with:
  - "id": the EXACT id from the raw finding (integer)
  - "title": a short descriptive title (5-10 words) that captures the finding's topic. Do NOT use raw section numbers (e.g. "3.2.1.1"), table IDs (e.g. "Table: table_12"), or document headings. Write a meaningful title like "Semaglutide Half-Life in T2DM Patients" or "Dose-Dependent Trough Concentration Increase".
  - "summary": a clear, readable 1-3 sentence summary of the finding. Remove any OCR artifacts, page numbers, redaction notices, or gibberish. If the raw text is mostly noise, write "No actionable finding" instead.
  - "confidence": "high" if the finding contains clear factual content, "medium" if partially useful, "low" if mostly noise

IMPORTANT RULES:
- Strip out OCR artifacts like random numbers, dates in odd formats, redaction notices (e.g. "Page(s) has been Withheld"), and document metadata noise
- Transform raw table fragments into readable prose. NEVER output raw pipe-delimited content like "Column | Value | Column | Value"
- If the raw content is unintelligible, just document boilerplate, or trivially granular (e.g., "Lysate sensitivity is within the specified limit"), set confidence to "low"
- Mark "[not finalized]" placeholders and section cross-references as confidence "low"
- Each summary should be a complete, useful insight that a pharma executive could act on — not a lab test result or a section header
- REJECT obvious or matter-of-fact statements that any reader would already assume. Examples of what to mark as "low" confidence:
  * Generic facility descriptions (e.g., "The manufacturing site is equipped with state-of-the-art facilities, including clean rooms")
  * Compliance boilerplate (e.g., "The site is subject to regular inspections by regulatory agencies to ensure compliance with GMP")
  * Isolated trivial facts with no strategic implication (e.g., "The warehouse is 15 square meters", "The batch size is 500 kg")
  * Descriptions of standard processes that are expected for any pharma company (e.g., "Quality control testing is performed on each batch")
- A good key finding should be SURPRISING, SPECIFIC, and DECISION-RELEVANT — something that could change an investment thesis, flag a risk, or highlight a competitive advantage. Ask: "Would a diligence analyst highlight this in a board memo?" If not, mark it "low"

Return ONLY the JSON object, no other text."""


def _clean_chunk_content(text: str) -> str:
    """Remove common OCR artifacts and document noise from chunk text before sending to LLM."""
    import re

    # Remove redaction/withholding notices (full line)
    text = re.sub(r".*Page\(s\) has been Withheld.*", "", text, flags=re.IGNORECASE)
    text = re.sub(r".*Withheld in Full as b\d.*", "", text, flags=re.IGNORECASE)
    # Remove digital signature blocks (e.g. "Digitally signed by ... GUID: ...")
    text = re.sub(
        r"Digitally signed by[^.]*?(?:GUID:\s*[\da-f]+[.\s]?|$)",
        "", text, flags=re.IGNORECASE,
    )
    # Remove GUIDs and long hex strings
    text = re.sub(r"\bGUID:\s*[\da-fA-F]{10,}[\da-fA-F.]*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\b[\da-fA-F]{20,}\b", "", text)
    # Remove long numeric/alphanumeric ID strings (e.g. "092342 19200300 1001 1 1300101")
    text = re.sub(r"\b[\d\s]{10,}\b", " ", text)
    # Remove standalone date-time stamps like "Date: 2017 07 27 160248 0100 135"
    text = re.sub(r"Date:\s*[\d\s\-:]+", "", text, flags=re.IGNORECASE)
    # Remove raw table ID markers like "[TABLE: table_3]" or "[TABLE: table_4]"
    text = re.sub(r"\[TABLE:\s*table_\d+\]", "", text, flags=re.IGNORECASE)
    # Remove "page X of Y" / "page X of Chapter Y" references
    text = re.sub(r"page\s+\d+\s+of\s+\w+", "", text, flags=re.IGNORECASE)
    # Remove TOC-style entries: "Chapter VI", "Section VIII", roman numeral references
    text = re.sub(r"\bChapter\s+[IVXLCDM]+\b", "", text, flags=re.IGNORECASE)
    # Remove "Life Cycle Knowledge Information" boilerplate
    text = re.sub(r"Life Cycle Knowledge Information/?.*?(?=\.|$)", "", text, flags=re.IGNORECASE)
    # Remove "Final Risk Assessment:" followed by short labels
    text = re.sub(
        r"Final Risk Assessment:?\s*(?:API|Drug product|Process|Facilities|Drug)\s*\w*",
        "", text, flags=re.IGNORECASE,
    )
    # Remove signature-like patterns (e.g. "Suong T. ( Tran-S")
    text = re.sub(r"\b[A-Z][a-z]+\s+[A-Z]\.\s*\(\s*\w+-\w*", "", text)
    # Remove reviewer/discipline table rows (e.g. "DISCIPLINE | REVIEWER | DIVISION/OFFICE ...")
    text = re.sub(
        r"(?:DISCIPLINE|REVIEWER|DIVISION/OFFICE)[\s|]+.*?(?=\n|$)",
        "", text, flags=re.IGNORECASE,
    )
    # Remove "none" placeholders from table fragments like "API none Drug product none"
    text = re.sub(r"\b\w+\s+none\b", "", text, flags=re.IGNORECASE)
    # Remove "immediately following this page" boilerplate
    text = re.sub(r"immediately following this page", "", text, flags=re.IGNORECASE)
    # Remove CCI/TS markers
    text = re.sub(r"\(CCI/TS\)", "", text, flags=re.IGNORECASE)
    # Remove "See Executive Summary" cross-references with no substance
    text = re.sub(r"See Executive Summary\b", "", text, flags=re.IGNORECASE)
    # Remove "[not finalized ...]" and "[not finalized by GRMP goal; see ...]" placeholders
    text = re.sub(r"\[not finalized[^\]]*\]", "", text, flags=re.IGNORECASE)
    # Remove "see CDTL's memo" cross-references
    text = re.sub(r"see CDTL'?s memo", "", text, flags=re.IGNORECASE)
    # Remove raw pipe-delimited table rows where most cells are empty/placeholder
    # e.g. "Proposed Indication(s) | | Duration of Treatment | | Maximum Daily Dose | |"
    text = re.sub(r"(?:\w[\w\s()]*\|\s*){3,}", "", text)
    # Remove section cross-reference boilerplate like "(Section 2.3.P.2, Pharmaceutical Development; Section 3.2.P.2.5, ...)"
    text = re.sub(
        r"\(Section\s+[\d.]+[^)]*(?:;\s*Section\s+[\d.]+[^)]*)*\)",
        "", text, flags=re.IGNORECASE,
    )
    # Collapse excessive whitespace
    text = re.sub(r"\s+", " ", text).strip()

    return text


def _is_noise_chunk(text: str) -> bool:
    """Return True if cleaned text is mostly document metadata / boilerplate noise."""
    import re

    if len(text) < 30:
        return True

    noise_signals = [
        r"Digitally signed by",
        r"GUID:\s*[\da-fA-F]",
        r"DISCIPLINE\s*\|?\s*REVIEWER",
        r"Regulatory Business Process Manager",
        r"ATTACHMENT\s+[IVXLCDM\d]+:\s*Final Risk",
        r"^\[.*\]\s*See Executive Summary",
        r"^\[TABLE:\s*table_\d+\]",
    ]
    noise_count = sum(1 for p in noise_signals if re.search(p, text, re.IGNORECASE))
    if noise_count >= 2:
        return True

    # If the text is mostly pipe-delimited cells with person names / roles, it's a reviewer table
    pipe_segments = text.split("|")
    if len(pipe_segments) > 6:
        role_keywords = ["manager", "reviewer", "division", "office", "director", "supervisor"]
        role_hits = sum(1 for seg in pipe_segments if any(kw in seg.lower() for kw in role_keywords))
        if role_hits >= 3:
            return True

    # Chunks dominated by "[not finalized]" placeholders are useless
    not_finalized_count = len(re.findall(r"\[not finalized", text, re.IGNORECASE))
    if not_finalized_count >= 2:
        return True

    # Pipe-delimited table rows where most cells are blank/placeholder
    if pipe_segments and len(pipe_segments) > 4:
        empty_cells = sum(1 for seg in pipe_segments if len(seg.strip()) < 3)
        if empty_cells > len(pipe_segments) * 0.5:
            return True

    # Table of contents entries (dotted leaders + page numbers)
    toc_matches = len(re.findall(r"\.{4,}\s*\d+", text))
    if toc_matches >= 2:
        return True

    # After cleaning, check if text is just a section header with no substance
    cleaned = _clean_chunk_content(text)
    if len(cleaned) < 50:
        return True

    return False


def build_context_from_chunks(chunks: list[dict[str, Any]], max_tokens: int = 4000) -> str:
    """Build a structured context string from retrieved chunks.

    Separates text and table chunks, sorts by page order within each group,
    and formats with clear headers so the LLM can distinguish content types.
    """
    text_chunks: list[tuple[str, str]] = []  # (header, content)
    table_chunks: list[tuple[str, str]] = []

    estimated_tokens = 0

    # Sort chunks by page order (secondary to relevance ordering from caller)
    def _page_sort_key(c: dict[str, Any]) -> int:
        try:
            return int((c.get("metadata") or {}).get("start_page", 9999))
        except (TypeError, ValueError):
            return 9999

    sorted_chunks = sorted(chunks, key=_page_sort_key)

    for chunk in sorted_chunks:
        raw_content = chunk.get("content", "")
        # Skip noise chunks before cleaning to avoid wasting context tokens
        if _is_noise_chunk(raw_content):
            continue
        content = _clean_chunk_content(raw_content)
        metadata = chunk.get("metadata", {})

        if len(content) < 20:
            continue

        chunk_tokens = len(content) // 4
        if estimated_tokens + chunk_tokens > max_tokens:
            break

        source = metadata.get("source", "Unknown")
        page = metadata.get("start_page", "")
        section = metadata.get("section_heading", "")
        chunk_id = chunk.get("id", "")
        chunk_type = metadata.get("chunk_type") or chunk.get("chunk_type", "text")

        if chunk_type == "table":
            header = f"[DATA TABLE: {section or 'Table'}"
            if chunk_id:
                header += f" | Chunk ID: {chunk_id}"
            if page:
                header += f" | Page {page}"
            header += f" | Source: {source}]"
            table_chunks.append((header, content))
        else:
            header = f"[Section: {section or 'General'}"
            if chunk_id:
                header += f" | Chunk ID: {chunk_id}"
            if page:
                header += f" | Page {page}"
            header += f" | Source: {source}]"
            text_chunks.append((header, content))

        estimated_tokens += chunk_tokens

    # Assemble: text sections first, then tables clearly separated
    parts = []
    for header, content in text_chunks:
        parts.append(f"{header}\n{content}")

    if table_chunks:
        parts.append("--- TABLES ---")
        for header, content in table_chunks:
            parts.append(f"{header}\n{content}")

    return "\n\n---\n\n".join(parts)
