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
    "key_findings": ["List of important findings about the molecule - each as a complete, readable sentence"]
}}

IMPORTANT INSTRUCTIONS:
- Transform raw table data into readable text. Do NOT copy table formatting like "| column | value |"
- If data shows "[not finalized]" or placeholder text, omit that field or describe what IS known
- Write clear descriptions that explain complex concepts simply
- Only include fields where information is clearly stated in the documents. Use null for missing information."""


CLINICAL_EXTRACTION_PROMPT = """You are a clinical trials expert. Extract clinical highlights from the provided excerpts.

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
            "patient_population": "..."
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
- DO NOT use conversational filler."""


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
            "actionable_insight": "What action or decision this informs - be specific"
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
- Extract only factual strategic information from the documents."""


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
            "mitigation": "Any mentioned mitigation strategies or recommendations"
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
- Be thorough but only cite risks supported by the document content."""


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
            "tags": ["relevant", "tags"]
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

IMPORTANT: Transform raw data into readable summaries. Do not include raw table formatting or placeholder text like "[not finalized]". If information is incomplete or pending, describe what is known and what is pending."""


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
            "tags": ["relevant", "tags"]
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

IMPORTANT: Transform raw data into readable summaries. Do not include raw table formatting. Describe processes and specifications in plain language."""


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
            "tags": ["relevant", "tags"]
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

IMPORTANT: Transform raw data into readable summaries. Clearly state patent numbers, dates, and coverage in plain language."""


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
            "tags": ["relevant", "tags"]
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

IMPORTANT: Transform raw data into readable summaries. Include specific numbers and projections where available."""

DOCUMENT_CLASSIFICATION_PROMPT = """You are a pharmaceutical document classifier. Given the following document filename and content preview, classify it into one or more categories.

Filename: {filename}

Content preview:
{content_preview}

Return a JSON object with:
- "categories": a list of applicable categories from: ["Clinical", "Regulatory", "Manufacturing", "IP", "Commercial", "Other"]
- "confidence": a number from 0 to 1 indicating how confident you are

Return ONLY the JSON object, no other text."""

KEY_FINDINGS_SUMMARY_PROMPT = """You are a pharmaceutical diligence analyst. Summarize the following key findings into clear, concise items.

Raw findings:
{items_json}

Return a JSON object with:
- "items": a list of objects, each with:
  - "title": a short title for the finding
  - "content": a clear summary of the finding
  - "importance": "high", "medium", or "low"

Return ONLY the JSON object, no other text."""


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

        header = f"[Source: {source}"
        if page:
            header += f", Page {page}"
        if section:
            header += f", Section: {section}"
        header += "]"

        context_parts.append(f"{header}\n{content}")
        estimated_tokens += chunk_tokens

    return "\n\n---\n\n".join(context_parts)
