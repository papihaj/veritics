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
        }

        if system_prompt:
            payload["system"] = system_prompt

        try:
            response = requests.post(url, json=payload, timeout=120)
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
        }

        if system_prompt:
            payload["system"] = system_prompt

        try:
            response = requests.post(url, json=payload, timeout=120)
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
        self.model = model or "mistralai/Mistral-7B-Instruct-v0.2"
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
            },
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
            start = response_text.find("{")
            end = response_text.rfind("}") + 1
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
    "source_chunk_ids": ["Chunk IDs used for this extraction"],
    "evidence_quotes": ["Exact quotes copied from the document excerpts (5-25 words each)"]
}}

IMPORTANT INSTRUCTIONS:
- Transform raw table data into readable text. Do NOT copy table formatting like "| column | value |"
- If data shows "[not finalized]" or placeholder text, omit that field or describe what IS known
- Write clear descriptions that explain complex concepts simply
- Only include fields where information is clearly stated in the documents. Use null for missing information.
- Do NOT add any information not explicitly stated in the document excerpts.
- Provide at least 1 evidence quote for any non-null field. If evidence is missing, set the field to null.
- Use only the ChunkID values shown in the excerpts for source_chunk_ids."""


KEY_FINDINGS_SUMMARY_PROMPT = """You are a pharmaceutical diligence analyst. Summarize each finding into a concise, readable insight.

INPUT FINDINGS (JSON list):
{items_json}

Return JSON in this exact format:
{{
    "items": [
        {{
            "id": 123,
            "summary": "1-2 sentence summary in plain English that captures the key insight. Preserve numbers, dates, and outcomes.",
            "confidence": "high/medium/low"
        }}
    ]
}}

IMPORTANT INSTRUCTIONS:
- Each summary MUST be fully self-contained and understandable on its own.
- Do NOT reference other findings by number (e.g. "Similar to finding #3" or "See above"). Every summary must stand alone.
- Be specific: instead of saying "unknown risk assessments in these areas", name the exact areas (e.g. "API, drug product, process, and facilities").
- Do NOT repeat the full text. Summarize only the key point.
- Keep each summary to 1-2 sentences, max 60 words.
- Preserve critical numbers, dates, and statistical results.
- If the input is a table, convert it to a readable sentence.
- Do not add facts that are not present in the input.
- If the finding is unclear, say so briefly and set confidence to low."""


DOCUMENT_CLASSIFICATION_PROMPT = """You are a pharmaceutical document analyst. Based on the document filename and content excerpts, classify this document into one or more categories.

DOCUMENT FILENAME: {filename}

CONTENT EXCERPTS (first ~2000 chars):
{content_preview}

Available categories:
- Clinical: Clinical trial protocols, results, safety data, patient outcomes, efficacy studies
- Regulatory: FDA/EMA submissions, regulatory filings, approval documents, IND/NDA applications
- Manufacturing: CMC documents, formulation, production processes, quality control, stability data
- IP: Patents, intellectual property, licensing agreements, exclusivity documentation
- Commercial: Market analysis, competitive landscape, pricing, commercialization plans
- Other: Documents that don't clearly fit the above categories

Return JSON in this exact format:
{{
    "categories": ["Category1", "Category2"],
    "primary_category": "The most relevant category",
    "confidence": "high/medium/low",
    "reasoning": "Brief explanation of why these categories were chosen"
}}

IMPORTANT:
- Choose 1-3 most relevant categories
- If the document clearly fits one category, return only that one
- Base classification on actual content, not just the filename
- If unsure, use "Other" with low confidence"""


CLINICAL_EXTRACTION_PROMPT = """You are a clinical trials expert. Based on the following document excerpts, extract clinical trial information and highlights.

DOCUMENT EXCERPTS:
{context}

Please extract clinical highlights in JSON format:
{{
    "highlights": [
        {{
            "title": "Brief descriptive title for this clinical finding",
            "content": "Clear, readable summary of the clinical finding (2-4 sentences). Transform any raw data or tables into plain English.",
            "trial_phase": "Phase 1/2/3 if mentioned",
            "endpoint_type": "Primary or Secondary",
            "result": "The outcome or result in plain language",
            "statistical_significance": "p-value or significance if mentioned",
            "patient_population": "Description of patient population",
            "source_chunk_ids": ["Chunk IDs used for this highlight"],
            "evidence_quotes": ["Exact quotes copied from the document excerpts (5-25 words each)"]
        }}
    ]
}}

Focus on:
- Efficacy results and endpoints
- Safety data and adverse events
- Patient response rates
- Statistical significance
- Trial design details

IMPORTANT INSTRUCTIONS:
- Transform raw table data into readable summaries. Do NOT copy table formatting like "| column | value |"
- If data shows "[not finalized]" or placeholder text, describe what IS known and note that details are pending
- Write in complete sentences that a non-expert could understand
- Include specific numbers and percentages where available
- Extract only factual information from the documents
- Do NOT add any information not explicitly stated in the document excerpts
- If you cannot find evidence quotes for a highlight, omit it
- Use only the ChunkID values shown in the excerpts for source_chunk_ids"""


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
            "source_chunk_ids": ["Chunk IDs used for this highlight"],
            "evidence_quotes": ["Exact quotes copied from the document excerpts (5-25 words each)"]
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
- Do NOT add any information not explicitly stated in the document excerpts.
- If you cannot find evidence quotes for a highlight, omit it.
- Use only the ChunkID values shown in the excerpts for source_chunk_ids."""


RISK_EXTRACTION_PROMPT = """You are a pharmaceutical risk analyst. Based on the following document excerpts, identify potential risks and concerns.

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
            "source_chunk_ids": ["Chunk IDs used for this risk"],
            "evidence_quotes": ["Exact quotes copied from the document excerpts (5-25 words each)"]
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
- Be thorough but only cite risks supported by the document content.
- Do NOT add any information not explicitly stated in the document excerpts.
- If you cannot find evidence quotes for a risk, omit it.
- Use only the ChunkID values shown in the excerpts for source_chunk_ids."""


# =============================================================================
# Asset Hub Category Extraction Prompts
# =============================================================================

REGULATORY_EXTRACTION_PROMPT = """You are a pharmaceutical regulatory affairs expert. Based on the following document excerpts, extract regulatory information and strategy details.

DOCUMENT EXCERPTS:
{context}

Please extract regulatory insights in JSON format:
{{
    "items": [
        {{
            "title": "Brief descriptive title for this regulatory item",
            "content": "Clear, readable summary of the regulatory information (2-4 sentences)",
            "importance": "high, medium, or low based on regulatory impact",
            "tags": ["relevant", "tags"],
            "source_chunk_ids": ["Chunk IDs used for this item"],
            "evidence_quotes": ["Exact quotes copied from the document excerpts (5-25 words each)"]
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

IMPORTANT: Transform raw data into readable summaries. Do not include raw table formatting or placeholder text like "[not finalized]". If information is incomplete or pending, describe what is known and what is pending.
- Do NOT add any information not explicitly stated in the document excerpts.
- If you cannot find evidence quotes for an item, omit it.
- Use only the ChunkID values shown in the excerpts for source_chunk_ids."""


MANUFACTURING_EXTRACTION_PROMPT = """You are a pharmaceutical manufacturing and CMC expert. Based on the following document excerpts, extract manufacturing and chemistry information.

DOCUMENT EXCERPTS:
{context}

Please extract manufacturing insights in JSON format:
{{
    "items": [
        {{
            "title": "Brief descriptive title for this manufacturing item",
            "content": "Clear, readable summary of the manufacturing information (2-4 sentences)",
            "importance": "high, medium, or low based on manufacturing impact",
            "tags": ["relevant", "tags"],
            "source_chunk_ids": ["Chunk IDs used for this item"],
            "evidence_quotes": ["Exact quotes copied from the document excerpts (5-25 words each)"]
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

IMPORTANT: Transform raw data into readable summaries. Do not include raw table formatting. Describe processes and specifications in plain language.
- Do NOT add any information not explicitly stated in the document excerpts.
- If you cannot find evidence quotes for an item, omit it.
- Use only the ChunkID values shown in the excerpts for source_chunk_ids."""


IP_EXTRACTION_PROMPT = """You are a pharmaceutical intellectual property expert. Based on the following document excerpts, extract IP and patent information.

DOCUMENT EXCERPTS:
{context}

Please extract IP insights in JSON format:
{{
    "items": [
        {{
            "title": "Brief descriptive title for this IP item",
            "content": "Clear, readable summary of the IP information (2-4 sentences)",
            "importance": "high, medium, or low based on IP significance",
            "tags": ["relevant", "tags"],
            "source_chunk_ids": ["Chunk IDs used for this item"],
            "evidence_quotes": ["Exact quotes copied from the document excerpts (5-25 words each)"]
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

IMPORTANT: Transform raw data into readable summaries. Clearly state patent numbers, dates, and coverage in plain language.
- Do NOT add any information not explicitly stated in the document excerpts.
- If you cannot find evidence quotes for an item, omit it.
- Use only the ChunkID values shown in the excerpts for source_chunk_ids."""


COMMERCIAL_EXTRACTION_PROMPT = """You are a pharmaceutical commercial strategy expert. Based on the following document excerpts, extract commercial and market information.

DOCUMENT EXCERPTS:
{context}

Please extract commercial insights in JSON format:
{{
    "items": [
        {{
            "title": "Brief descriptive title for this commercial item",
            "content": "Clear, readable summary of the commercial information (2-4 sentences)",
            "importance": "high, medium, or low based on commercial significance",
            "tags": ["relevant", "tags"],
            "source_chunk_ids": ["Chunk IDs used for this item"],
            "evidence_quotes": ["Exact quotes copied from the document excerpts (5-25 words each)"]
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

IMPORTANT: Transform raw data into readable summaries. Include specific numbers and projections where available.
- Do NOT add any information not explicitly stated in the document excerpts.
- If you cannot find evidence quotes for an item, omit it.
- Use only the ChunkID values shown in the excerpts for source_chunk_ids."""


def build_context_from_chunks(chunks: list[dict[str, Any]], max_tokens: int = 4000) -> str:
    """Build a context string from retrieved chunks."""
    context_parts = []
    estimated_tokens = 0

    for chunk in chunks:
        content = chunk.get("content", "")
        metadata = chunk.get("metadata", {})

        # Rough token estimate (4 chars per token)
        chunk_tokens = len(content) // 4

        if estimated_tokens + chunk_tokens > max_tokens:
            break

        # Format chunk with source info
        source = metadata.get("source", "Unknown")
        page = metadata.get("start_page", "")
        section = metadata.get("section_heading", "")
        chunk_id = chunk.get("id") or metadata.get("chunk_id")

        header = f"[Source: {source}"
        if chunk_id:
            header += f", ChunkID: {chunk_id}"
        if page:
            header += f", Page {page}"
        if section:
            header += f", Section: {section}"
        header += "]"

        context_parts.append(f"{header}\n{content}")
        estimated_tokens += chunk_tokens

    return "\n\n---\n\n".join(context_parts)
