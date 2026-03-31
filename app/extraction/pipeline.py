"""
Document processing pipeline for automatic document ingestion.
Orchestrates: S3 download -> Docling parsing -> Chunking -> Vectorization -> Storage
"""

import logging
import os
import re
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

import boto3
from dotenv import load_dotenv
from pypdf import PdfReader

from app.core.config import ALLOW_UNVERIFIED_COMPETITIVE_SOURCES, CREDIBLE_SOURCES, EMBEDDING_MODEL
from app.db.schema import Chunk, Document, ProjectFile, ProjectInsight, SessionLocal
from app.extraction.chunk.chunker import DocumentChunker
from app.extraction.document_builder import DocumentBuilder
from app.intelligence.grounding import (
    build_chunk_lookup,
    filter_grounded_items,
    normalize_text,
)
from app.intelligence.llm_client import (
    CLINICAL_EXTRACTION_PROMPT,
    COMMERCIAL_EXTRACTION_PROMPT,
    DOCUMENT_CLASSIFICATION_PROMPT,
    IP_EXTRACTION_PROMPT,
    KEY_FINDINGS_SUMMARY_PROMPT,
    MANUFACTURING_EXTRACTION_PROMPT,
    MOLECULE_EXTRACTION_PROMPT,
    REGULATORY_EXTRACTION_PROMPT,
    RISK_EXTRACTION_PROMPT,
    STRATEGIC_EXTRACTION_PROMPT,
    build_context_from_chunks,
    get_llm_client,
)

if TYPE_CHECKING:
    from docling.document_converter import DocumentConverter
    from app.extraction.vectorizer import Vectorizer
    from app.models.pinecone_client import PineconeClient

# Configure logging for pipeline
logger = logging.getLogger(__name__)
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s"))
    logger.addHandler(handler)
logger.setLevel(logging.INFO)

# Load environment variables
env_path = Path(__file__).parent.parent.parent / ".env"
load_dotenv(env_path)


def _clean_raw_content(text: str) -> str:
    """Clean OCR artifacts and document noise from raw chunk text."""
    from app.intelligence.llm_client import _clean_chunk_content

    return _clean_chunk_content(text)


def _is_noise(text: str) -> bool:
    """Check if text is mostly document metadata / boilerplate noise."""
    from app.intelligence.llm_client import _is_noise_chunk

    return _is_noise_chunk(text)


def _extract_pdf_date(file_path: str) -> datetime | None:
    """Extract creation or modification date from PDF metadata.

    Returns a datetime if found, otherwise None.
    """
    try:
        reader = PdfReader(file_path)
        info = reader.metadata
        if info is None:
            return None

        # Prefer creation date, fall back to modification date
        raw = info.get("/CreationDate") or info.get("/ModDate")
        if not raw:
            return None

        # PDF date format: D:YYYYMMDDHHmmSS (with optional timezone suffix)
        date_str = str(raw)
        if date_str.startswith("D:"):
            date_str = date_str[2:]

        # Strip timezone offset (e.g. +05'30' or Z)
        for tz_char in ("+", "-", "Z"):
            idx = date_str.find(tz_char)
            if idx >= 8:  # Only strip after date portion
                date_str = date_str[:idx]
                break

        # Remove apostrophes that some PDF writers add
        date_str = date_str.replace("'", "")

        # Parse progressively: full timestamp down to just year
        for fmt in ("%Y%m%d%H%M%S", "%Y%m%d%H%M", "%Y%m%d", "%Y%m", "%Y"):
            try:
                return datetime.strptime(date_str[: len(fmt.replace("%", ""))], fmt)
            except (ValueError, IndexError):
                continue

        return None
    except Exception as e:
        logger.warning(f"Could not extract PDF date: {e}")
        return None


class DocumentProcessor:
    """
    Orchestrates the full document processing pipeline:
    1. Download file from S3
    2. Parse with Docling
    3. Chunk the document
    4. Generate embeddings
    5. Store in ChromaDB and SQLite
    """

    def __init__(self):
        self.s3_client = boto3.client(
            "s3",
            aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
            aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
            region_name=os.getenv("AWS_REGION"),
        )
        self.bucket_name = os.getenv("AWS_BUCKET_NAME")
        self.vectorizer = None  # Lazy load
        self.chroma_client = None  # Lazy load
        self.converter = None  # Lazy load

    def _get_vectorizer(self) -> "Vectorizer":
        """Lazy load vectorizer using thread-safe singleton."""
        if self.vectorizer is None:
            from app.extraction.vectorizer import get_vectorizer

            self.vectorizer = get_vectorizer()
        return self.vectorizer

    def _get_vector_client(self) -> "PineconeClient":
        """Lazy load Pinecone vector database client."""
        if self.chroma_client is None:
            from app.models.pinecone_client import PineconeClient

            self.chroma_client = PineconeClient()
        return self.chroma_client

    def _get_llm_client(self):
        """Lazy load LLM client."""
        if not hasattr(self, "_llm_client") or self._llm_client is None:
            self._llm_client = get_llm_client()
        return self._llm_client

    def _get_converter(self) -> "DocumentConverter":
        """Lazy load Docling converter."""
        if self.converter is None:
            from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
            from docling.datamodel.base_models import InputFormat
            from docling.datamodel.pipeline_options import PdfPipelineOptions
            from docling.document_converter import DocumentConverter, PdfFormatOption

            pipeline_options = PdfPipelineOptions(
                do_ocr=True,
                do_table_structure=True,
                accelerator_options=AcceleratorOptions(
                    num_threads=4,
                    device=AcceleratorDevice.CPU,
                ),
            )
            self.converter = DocumentConverter(
                format_options={
                    InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options),
                }
            )
        return self.converter

    def _update_file_status(
        self, db, project_file_id: int, status: str, error_message: str | None = None
    ):
        """Update the processing status of a project file."""
        project_file = db.query(ProjectFile).filter(ProjectFile.id == project_file_id).first()
        if project_file:
            project_file.status = status
            if error_message:
                project_file.error_message = error_message
            if status == "completed":
                project_file.processed_at = datetime.utcnow()
            db.commit()

    def download_from_s3(self, s3_key: str, local_path: str) -> bool:
        """Download a file from S3 to a local path."""
        try:
            self.s3_client.download_file(self.bucket_name, s3_key, local_path)
            return True
        except Exception as e:
            logger.error(f"Error downloading from S3: {e}")
            return False

    def parse_document(self, file_path: str) -> dict[str, Any]:
        """Parse document using Docling and return structured output."""
        converter = self._get_converter()
        result = converter.convert(file_path)

        # Convert to structured schema
        builder = DocumentBuilder(result.document.export_to_dict())
        structured_doc = builder.build()

        # Convert to dict format expected by chunker
        return {
            "metadata": {
                "title": structured_doc.metadata.title,
                "authors": structured_doc.metadata.authors,
                "source": structured_doc.metadata.source,
                "page_count": structured_doc.metadata.page_count,
                "created_at": structured_doc.metadata.created_at,
                "parser": structured_doc.metadata.parser,
            },
            "sections": [
                {
                    "id": s.id,
                    "heading": s.heading,
                    "level": s.level,
                    "pages": s.pages,
                    "content_blocks": [
                        {
                            "type": cb.type,
                            "page": cb.page,
                            "order": cb.order,
                            "text": cb.text,
                            "table_id": cb.table_id,
                            "image_id": cb.image_id,
                            "position": cb.position,
                        }
                        for cb in s.content_blocks
                    ],
                    "children": [],
                }
                for s in structured_doc.sections
            ],
            "tables": {
                tid: {
                    "id": t.id,
                    "page": t.page,
                    "caption": t.caption,
                    "structure": t.structure,
                    "raw_markdown": t.raw_markdown,
                    "source": t.source,
                }
                for tid, t in structured_doc.tables.items()
            },
            "images": {
                iid: {
                    "id": i.id,
                    "page": i.page,
                    "role": i.role,
                    "caption": i.caption,
                }
                for iid, i in structured_doc.images.items()
            },
        }

    def chunk_document(self, structured_doc: dict[str, Any]) -> dict[str, Any]:
        """Chunk the structured document."""
        chunker = DocumentChunker(chunk_size=800, chunk_overlap=80)
        return chunker.chunk_document(structured_doc)

    def classify_document(self, filename: str, structured_doc: dict[str, Any]) -> list[str]:
        """
        Classify a document into categories using LLM.

        Args:
            filename: The document filename
            structured_doc: Parsed document structure

        Returns:
            List of category strings (e.g., ["Clinical", "Regulatory"])
        """
        llm = self._get_llm_client()

        # Build content preview from first few sections
        content_parts = []
        for section in structured_doc.get("sections", [])[:5]:
            if section.get("heading"):
                content_parts.append(f"## {section['heading']}")
            for block in section.get("content_blocks", [])[:3]:
                if block.get("text"):
                    content_parts.append(block["text"][:500])

        content_preview = "\n".join(content_parts)[:2000]

        if not content_preview:
            # Fallback: try to classify by filename alone
            content_preview = "(No content preview available)"

        try:
            prompt = DOCUMENT_CLASSIFICATION_PROMPT.format(
                filename=filename,
                content_preview=content_preview,
            )
            result = llm.generate_json(
                prompt,
                system_prompt="You are a pharmaceutical document classification expert.",
            )

            categories = result.get("categories", [])
            if not categories:
                primary = result.get("primary_category")
                if primary:
                    categories = [primary]

            # Validate categories
            valid_categories = {"Clinical", "Regulatory", "Manufacturing", "IP", "Commercial", "Other"}
            categories = [c for c in categories if c in valid_categories]

            if not categories:
                categories = ["Other"]

            logger.info(f"Document '{filename}' classified as: {categories}")
            return categories

        except Exception as e:
            logger.warning(f"Document classification failed: {e}")
            return ["Other"]

    def vectorize_and_store(
        self, chunked_data: dict[str, Any], project_id: int, document_id: int, source: str
    ) -> int:
        """
        Generate embeddings and store chunks in ChromaDB and SQLite.
        Returns the number of chunks stored.
        """
        vectorizer = self._get_vectorizer()
        chroma_client = self._get_vector_client()
        db = SessionLocal()

        try:
            chunks = chunked_data.get("chunks", [])
            key_findings = chunked_data.get("key_findings", [])

            # Build set of key finding section IDs
            key_finding_section_ids = {kf.get("section_id") for kf in key_findings}

            # Prepare all chunks for processing
            all_chunks = []
            for idx, chunk_data in enumerate(chunks):
                # Determine if this is a key finding
                is_key_finding = (
                    chunk_data.get("is_key_finding", False)
                    or chunk_data.get("section_id") in key_finding_section_ids
                )

                chunk_id = f"proj_{project_id}_doc_{document_id}_chunk_{idx}"
                all_chunks.append(
                    {
                        "id": chunk_id,
                        "chunk_index": idx,
                        "chunk_type": chunk_data.get("chunk_type", "text"),
                        "content": chunk_data.get("content", ""),
                        "is_key_finding": is_key_finding,
                        "metadata": {
                            "section_id": chunk_data.get("section_id"),
                            "section_heading": chunk_data.get("section_heading"),
                            "start_page": chunk_data.get("start_page"),
                            "end_page": chunk_data.get("end_page"),
                            "token_count": chunk_data.get("token_count"),
                            "source": source,
                        },
                    }
                )

            if not all_chunks:
                return 0

            # Generate embeddings in batch
            from app.extraction.vectorizer import prepare_chunk_for_embedding

            texts = [prepare_chunk_for_embedding(chunk) for chunk in all_chunks]
            embeddings = vectorizer.embed_batch(texts, batch_size=32, show_progress=False)

            # Prepare data for ChromaDB
            chroma_ids = [chunk["id"] for chunk in all_chunks]
            chroma_metadatas = []

            for chunk in all_chunks:
                # Flatten metadata for Chroma - include project_id for filtering
                flat_metadata = {
                    "project_id": str(project_id),
                    "document_id": str(document_id),
                    "chunk_type": chunk["chunk_type"],
                    "chunk_index": chunk["chunk_index"],
                    "is_key_finding": chunk["is_key_finding"],
                }
                # Add other metadata fields
                for key, value in chunk["metadata"].items():
                    if value is not None and not isinstance(value, (dict, list)):
                        flat_metadata[key] = str(value)

                chroma_metadatas.append(flat_metadata)

            # Store in Pinecone with project namespace
            chroma_client.add_chunks(
                ids=chroma_ids,
                embeddings=embeddings,
                documents=texts,
                metadatas=chroma_metadatas,
                namespace=f"project_{project_id}",
            )

            # Store in SQLite
            for chunk in all_chunks:
                db_chunk = Chunk(
                    document_id=document_id,
                    project_id=project_id,
                    chunk_index=chunk["chunk_index"],
                    chunk_type=chunk["chunk_type"],
                    content=chunk["content"],
                    chunk_metadata=chunk["metadata"],
                    is_key_finding=chunk["is_key_finding"],
                    chroma_id=chunk["id"],
                    embedding_model=EMBEDDING_MODEL,
                    created_at=datetime.utcnow(),
                )
                db.add(db_chunk)

            db.commit()
            return len(all_chunks)

        finally:
            db.close()

    def extract_insights(
        self, project_id: int, source_filename: str, categories: list[str] | None = None
    ) -> dict[str, int]:
        """
        Run LLM extraction for selected categories and store insights in database.
        This is called after document processing to extract structured insights.

        Returns:
            Dictionary with count of insights extracted per category
        """
        db = SessionLocal()

        # Define extraction categories with their queries and prompts
        extraction_categories = {
            "clinical": {
                "insight_type": "highlight",
                "queries": [
                    "What are the clinical trial results and efficacy data?",
                    "What safety data and adverse events were observed?",
                    "What were the primary and secondary endpoints?",
                ],
                "prompt": CLINICAL_EXTRACTION_PROMPT,
                "system_prompt": "You are a clinical trials expert. Extract and summarize clinical information clearly. Transform raw data into readable insights.",
                "result_key": "highlights",
            },
            "regulatory": {
                "insight_type": "finding",
                "queries": [
                    "What is the regulatory approval status and pathway?",
                    "What regulatory designations does this drug have?",
                    "What are the FDA or EMA submission plans?",
                ],
                "prompt": REGULATORY_EXTRACTION_PROMPT,
                "system_prompt": "You are a pharmaceutical regulatory affairs expert. Extract and summarize regulatory information clearly.",
                "result_key": "items",
            },
            "manufacturing": {
                "insight_type": "finding",
                "queries": [
                    "What is the drug formulation and manufacturing process?",
                    "What are the CMC specifications and quality controls?",
                    "What is the stability data and shelf life?",
                ],
                "prompt": MANUFACTURING_EXTRACTION_PROMPT,
                "system_prompt": "You are a pharmaceutical manufacturing expert. Extract and summarize CMC information clearly.",
                "result_key": "items",
            },
            "ip": {
                "insight_type": "finding",
                "queries": [
                    "What patents protect this drug and when do they expire?",
                    "What regulatory exclusivity periods apply?",
                    "What licensing agreements exist?",
                ],
                "prompt": IP_EXTRACTION_PROMPT,
                "system_prompt": "You are a pharmaceutical IP expert. Extract and summarize intellectual property information clearly.",
                "result_key": "items",
            },
            "commercial": {
                "insight_type": "finding",
                "queries": [
                    "What is the target market size and opportunity?",
                    "Who are the competitors and what is the differentiation?",
                    "What is the pricing and reimbursement strategy?",
                ],
                "prompt": COMMERCIAL_EXTRACTION_PROMPT,
                "system_prompt": "You are a pharmaceutical commercial strategy expert. Extract and summarize market information clearly.",
                "result_key": "items",
            },
            "strategic": {
                "insight_type": "highlight",
                "queries": [
                    "What are the key strategic considerations for this asset?",
                    "What partnership or licensing opportunities exist?",
                    "What is the competitive positioning?",
                ],
                "prompt": STRATEGIC_EXTRACTION_PROMPT,
                "system_prompt": "You are a biotech strategy consultant. Extract strategic insights clearly.",
                "result_key": "highlights",
            },
            "risk": {
                "insight_type": "risk",
                "queries": [
                    "What are the safety risks and concerns?",
                    "What regulatory or clinical risks exist?",
                    "What competitive or commercial risks are present?",
                ],
                "prompt": RISK_EXTRACTION_PROMPT,
                "system_prompt": "You are a pharmaceutical risk analyst. Identify and clearly describe risks.",
                "result_key": "risks",
            },
            "molecule": {
                "insight_type": "info",
                "queries": [
                    "What is the drug name and mechanism of action?",
                    "What is the target and indication?",
                    "What phase is the drug in development?",
                ],
                "prompt": MOLECULE_EXTRACTION_PROMPT,
                "system_prompt": "You are a pharmaceutical analyst expert. Extract molecule/drug information clearly.",
                "result_key": None,  # Special handling for molecule
            },
        }

        tag_to_category = {
            "Clinical": "clinical",
            "Regulatory": "regulatory",
            "Manufacturing": "manufacturing",
            "IP": "ip",
            "Commercial": "commercial",
            "Strategic": "strategic",
            "Risk": "risk",
            "Molecule": "molecule",
        }

        if categories is None:
            categories_to_extract = list(extraction_categories.keys())
        else:
            normalized = []
            for tag in categories:
                mapped = tag_to_category.get(tag)
                if mapped and mapped in extraction_categories:
                    normalized.append(mapped)
            # Always extract molecule data regardless of file category tags
            if "molecule" not in normalized:
                normalized.append("molecule")
            categories_to_extract = sorted(set(normalized))

        if not categories_to_extract:
            return {}

        insights_count = dict.fromkeys(categories_to_extract, 0)

        def _run_category(category: str, config: dict[str, Any]) -> list[dict[str, Any]]:
            from app.extraction.vectorizer import get_vectorizer
            from app.intelligence.reranker import get_reranker
            from app.models.pinecone_client import PineconeClient

            vectorizer = get_vectorizer()
            chroma_client = PineconeClient()
            llm = get_llm_client()

            relevant_chunks: list[dict[str, Any]] = []
            seen_ids = set()

            for query in config["queries"]:
                try:
                    results = chroma_client.search_by_text(
                        query_text=query,
                        vectorizer=vectorizer,
                        n_results=15,
                        where={
                            "$and": [
                                {"project_id": str(project_id)},
                                {"source": source_filename},
                            ]
                        },
                        namespace=f"project_{project_id}",
                    )
                    if results["ids"] and len(results["ids"]) > 0:
                        for i in range(len(results["ids"][0])):
                            chunk_id = results["ids"][0][i]
                            if chunk_id not in seen_ids:
                                seen_ids.add(chunk_id)
                                relevant_chunks.append(
                                    {
                                        "id": chunk_id,
                                        "content": results["documents"][0][i],
                                        "metadata": results["metadatas"][0][i],
                                        "distance": results["distances"][0][i],
                                    }
                                )
                except Exception as e:
                    logger.warning(f"Search error for {category}: {e}")
                    continue

            if not relevant_chunks:
                return []

            # Filter out noise chunks before ranking
            relevant_chunks = [
                c for c in relevant_chunks if not _is_noise(c.get("content", ""))
            ]
            if not relevant_chunks:
                return []

            relevant_chunks.sort(key=lambda x: x["distance"])

            # Rerank using the first query as the primary relevance signal
            if len(relevant_chunks) > 1:
                try:
                    reranker = get_reranker()
                    relevant_chunks = reranker.rerank(
                        config["queries"][0], relevant_chunks, top_k=18
                    )
                except Exception as e:
                    logger.warning(f"Reranking failed for {category}, using distance order: {e}")

            top_chunks = relevant_chunks[:18]
            context = build_context_from_chunks(top_chunks)

            prompt = config["prompt"].format(context=context)
            extracted_data = llm.generate_json(prompt, system_prompt=config["system_prompt"])

            if category == "molecule":
                chunk_lookup = build_chunk_lookup(top_chunks)
                source_chunk_ids = extracted_data.get("source_chunk_ids") or []
                if isinstance(source_chunk_ids, str):
                    source_chunk_ids = [source_chunk_ids]
                evidence_quotes = extracted_data.get("evidence_quotes") or []
                if isinstance(evidence_quotes, str):
                    evidence_quotes = [evidence_quotes]
                if not source_chunk_ids:
                    source_chunk_ids = [c["id"] for c in top_chunks if c.get("id")]

                # Validate grounding: molecule name must appear in excerpts,
                # and at least one evidence quote must be supported.
                chunk_contents = [
                    chunk_lookup[cid]["content"]
                    for cid in source_chunk_ids
                    if cid in chunk_lookup
                ]
                if not chunk_contents:
                    return []

                # Ensure the molecule name appears in the retrieved excerpts
                name = extracted_data.get("name") or ""
                normalized_name = normalize_text(name)
                if not normalized_name:
                    return []
                normalized_chunks = [normalize_text(c) for c in chunk_contents if c]
                if not any(normalized_name in chunk for chunk in normalized_chunks):
                    return []

                # Require at least one evidence quote grounded in the excerpts
                # (not ALL — OCR artifacts in FDA PDFs can corrupt individual quotes)
                if evidence_quotes:
                    any_supported = any(
                        any(normalize_text(q) in nc for nc in normalized_chunks)
                        for q in evidence_quotes
                        if q and normalize_text(q)
                    )
                    if not any_supported:
                        return []

                # Require at least one valid chunk ID (not all — LLM may
                # hallucinate some IDs while getting others right)
                valid_chunk_ids = [cid for cid in source_chunk_ids if cid in chunk_lookup]
                valid_molecule = (
                    bool(extracted_data)
                    and extracted_data.get("name")
                    and len(valid_chunk_ids) > 0
                )
                if not valid_molecule:
                    return []

                return [
                    {
                        "category": "molecule",
                        "insight_type": "info",
                        "title": extracted_data.get("name", "Drug Information"),
                        "content": (
                            "Mechanism: "
                            f"{extracted_data.get('mechanism_of_action', 'Not specified')}. "
                            "Target: "
                            f"{extracted_data.get('target', 'Not specified')}. "
                            "Indication: "
                            f"{extracted_data.get('indication', 'Not specified')}."
                        ),
                        "importance": "high",
                        "extra_data": {
                            "name": extracted_data.get("name"),
                            "mechanism": extracted_data.get("mechanism_of_action"),
                            "target": extracted_data.get("target"),
                            "indication": extracted_data.get("indication"),
                            "phase": extracted_data.get("phase"),
                            "chemical_class": extracted_data.get("chemical_class"),
                            "route_of_administration": extracted_data.get(
                                "route_of_administration"
                            ),
                            "key_findings": extracted_data.get("key_findings", []),
                            "evidence_quotes": evidence_quotes,
                            "source_chunk_ids": valid_chunk_ids,
                            "source": source_filename,
                        },
                    }
                ]

            items = extracted_data.get(config["result_key"], [])
            require_credible = category in ("commercial", "strategic")
            items = filter_grounded_items(
                items,
                top_chunks,
                require_credible_sources=require_credible,
                credible_sources=CREDIBLE_SOURCES,
                allow_unverified_sources=ALLOW_UNVERIFIED_COMPETITIVE_SOURCES,
                strict_quote_matching=True,
            )

            chunk_lookup = build_chunk_lookup(top_chunks)

            def _resolve_item_chunks_and_page(item: dict[str, Any]) -> tuple[list[str], int | None]:
                source_chunk_ids = item.get("source_chunk_ids") or []
                if isinstance(source_chunk_ids, str):
                    source_chunk_ids = [source_chunk_ids]

                valid_chunk_ids = [cid for cid in source_chunk_ids if cid in chunk_lookup]

                if not valid_chunk_ids:
                    quotes = item.get("evidence_quotes") or []
                    if isinstance(quotes, str):
                        quotes = [quotes]
                    normalized_quotes = [normalize_text(q) for q in quotes if q]
                    if normalized_quotes:
                        for cid, chunk in chunk_lookup.items():
                            chunk_text = normalize_text(chunk.get("content", ""))
                            if not chunk_text:
                                continue
                            if any(q in chunk_text for q in normalized_quotes):
                                valid_chunk_ids = [cid]
                                break

                if not valid_chunk_ids:
                    valid_chunk_ids = [c["id"] for c in top_chunks if c.get("id")][:1]

                page = None
                for cid in valid_chunk_ids:
                    page_value = chunk_lookup.get(cid, {}).get("start_page")
                    if page_value is not None:
                        try:
                            page = int(page_value)
                        except (TypeError, ValueError):
                            page = None
                        if page and page > 0:
                            break

                return valid_chunk_ids, page

            insights: list[dict[str, Any]] = []
            for item in items[:10]:
                content = item.get("content", item.get("description", ""))
                if not content:
                    continue

                title = item.get("title", item.get("category", f"{category.title()} Finding"))
                resolved_chunk_ids, resolved_page = _resolve_item_chunks_and_page(item)

                insights.append(
                    {
                        "category": category,
                        "insight_type": config["insight_type"],
                        "title": title[:500] if title else None,
                        "content": content,
                        "importance": item.get("importance", item.get("severity", "medium")).lower(),
                        "extra_data": {
                            "source": source_filename,
                            "page": resolved_page,
                            "trial_phase": item.get("trial_phase"),
                            "endpoint": item.get("endpoint_type"),
                            "result": item.get("result"),
                            "statistical_significance": item.get("statistical_significance"),
                            "patient_population": item.get("patient_population"),
                            "evidence": item.get("evidence"),
                            "mitigation": item.get("mitigation"),
                            "actionable_insight": item.get("actionable_insight"),
                            "regulatory_implication": item.get("regulatory_implication"),
                            "tags": item.get("tags", []),
                            "evidence_quotes": item.get("evidence_quotes", []),
                            "source_chunk_ids": resolved_chunk_ids,
                        },
                    }
                )

            return insights

        try:
            try:
                # Only delete insights that came from this specific source file
                existing = (
                    db.query(ProjectInsight)
                    .filter(
                        ProjectInsight.project_id == project_id,
                        ProjectInsight.category.in_(categories_to_extract),
                    )
                    .all()
                )
                deleted_count = 0
                for ins in existing:
                    if (ins.extra_data or {}).get("source") == source_filename:
                        db.delete(ins)
                        deleted_count += 1
                db.commit()
                if deleted_count > 0:
                    logger.info(
                        f"Cleared {deleted_count} existing insights for project {project_id} "
                        f"from source '{source_filename}'"
                    )
            except Exception as e:
                logger.warning(f"Failed to clear existing insights: {e}")
                db.rollback()

            all_insights: list[dict[str, Any]] = []
            max_workers = min(4, len(categories_to_extract))

            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                futures = {
                    executor.submit(_run_category, category, extraction_categories[category]): category
                    for category in categories_to_extract
                }

                for future in as_completed(futures):
                    category = futures[future]
                    try:
                        insights = future.result()
                        if insights:
                            insights_count[category] = len(insights)
                            all_insights.extend(insights)
                    except Exception as e:
                        logger.error(f"LLM extraction error for {category}: {e}")
                        insights_count[category] = 0

            # Deduplicate: if two categories produced the same content,
            # keep only the first occurrence (by insertion order).
            seen_content: set[str] = set()
            deduped_insights: list[dict[str, Any]] = []
            for item in all_insights:
                # Normalize for comparison: lowercase, strip whitespace
                content_key = item["content"].strip().lower()
                if content_key in seen_content:
                    # Decrement the count for the duplicate's category
                    insights_count[item["category"]] = max(
                        0, insights_count.get(item["category"], 1) - 1
                    )
                    continue
                seen_content.add(content_key)
                deduped_insights.append(item)

            if len(all_insights) != len(deduped_insights):
                logger.info(
                    f"Deduplicated {len(all_insights) - len(deduped_insights)} "
                    f"cross-category duplicate insights for project {project_id}"
                )

            for item in deduped_insights:
                insight = ProjectInsight(
                    project_id=project_id,
                    category=item["category"],
                    insight_type=item["insight_type"],
                    title=item.get("title"),
                    content=item["content"],
                    importance=item.get("importance", "medium"),
                    extra_data=item.get("extra_data", {}),
                )
                db.add(insight)

            db.commit()
            return insights_count

        except Exception as e:
            logger.error(f"Error in extract_insights: {e}")
            db.rollback()
            return insights_count

        finally:
            db.close()

    def extract_key_findings(self, project_id: int, source_filename: str) -> int:
        """
        Summarize key finding chunks using LLM and store as ProjectInsight records.
        This pre-computes summaries so the endpoint can return them instantly.

        Returns:
            Number of key findings extracted and stored
        """
        import json
        from app.intelligence.reranker import get_reranker

        db = SessionLocal()
        llm = self._get_llm_client()

        try:
            # Clear existing key_finding insights for this source file only
            existing = (
                db.query(ProjectInsight)
                .filter(
                    ProjectInsight.project_id == project_id,
                    ProjectInsight.category == "key_finding",
                )
                .all()
            )
            deleted = 0
            for ins in existing:
                if (ins.extra_data or {}).get("source") == source_filename:
                    db.delete(ins)
                    deleted += 1
            if deleted > 0:
                logger.info(f"Cleared {deleted} existing key_finding insights for project {project_id}")
            db.commit()

            # Get key finding chunks from heading-based heuristic
            heuristic_chunks = (
                db.query(Chunk)
                .join(Document, Chunk.document_id == Document.id)
                .filter(
                    Chunk.project_id == project_id,
                    Chunk.is_key_finding == True,  # noqa: E712
                    Document.filename == source_filename,
                )
                .order_by(Chunk.chunk_index)
                .limit(20)
                .all()
            )

            # Also retrieve key findings via semantic search to catch
            # conclusions/findings that don't match heading heuristics
            retrieval_queries = [
                "key conclusions, primary outcomes, major findings",
                "safety concerns, adverse events, limitations, benefit-risk assessment",
                "primary endpoint results, statistical significance, efficacy summary",
            ]
            chroma_client = self._get_vector_client()
            vectorizer = self._get_vectorizer()

            seen_chunk_ids = {c.id for c in heuristic_chunks}
            retrieval_chunks = []
            for query in retrieval_queries:
                try:
                    results = chroma_client.search_by_text(
                        query_text=query,
                        vectorizer=vectorizer,
                        n_results=10,
                        where={"project_id": str(project_id)},
                        namespace=f"project_{project_id}",
                    )
                    if results["ids"] and results["ids"][0]:
                        for i in range(len(results["ids"][0])):
                            chroma_id = results["ids"][0][i]
                            # Find the DB chunk by chroma_id, skip if already covered
                            db_chunk = (
                                db.query(Chunk)
                                .filter(Chunk.chroma_id == chroma_id)
                                .first()
                            )
                            if db_chunk and db_chunk.id not in seen_chunk_ids:
                                seen_chunk_ids.add(db_chunk.id)
                                retrieval_chunks.append(db_chunk)
                except Exception as e:
                    logger.warning(f"Retrieval-based key finding search failed: {e}")
                    continue

            # Rerank retrieval chunks to keep only the most relevant
            if retrieval_chunks:
                try:
                    reranker = get_reranker()
                    rerank_items = [
                        {"content": c.content, "_db_chunk": c} for c in retrieval_chunks
                    ]
                    reranked = reranker.rerank(
                        "key findings, conclusions, primary outcomes, safety signals",
                        rerank_items,
                        top_k=10,
                    )
                    retrieval_chunks = [item["_db_chunk"] for item in reranked]
                except Exception:
                    retrieval_chunks = retrieval_chunks[:10]

            chunks = list(heuristic_chunks) + retrieval_chunks
            # Filter out noise chunks (signatures, reviewer tables, GUIDs, etc.)
            chunks = [c for c in chunks if not _is_noise(c.content)]
            if not chunks:
                return 0

            # Deduplicate by content similarity (exact match after cleaning)
            seen_content: set[str] = set()
            deduped_chunks = []
            for c in chunks:
                cleaned = _clean_raw_content(c.content[:500]).strip().lower()
                if cleaned and cleaned not in seen_content:
                    seen_content.add(cleaned)
                    deduped_chunks.append(c)
            chunks = deduped_chunks

            # Prepare items for summarization
            raw_items = []
            for c in chunks:
                metadata = c.chunk_metadata or {}
                raw_items.append({
                    "id": c.id,
                    "content": _clean_raw_content(c.content[:2000]),
                    "section_heading": metadata.get("section_heading"),
                    "page": metadata.get("start_page"),
                    "source": metadata.get("source"),
                })

            # Summarize in batches
            summaries = {}
            batch_size = 10  # Larger batches for fewer LLM calls

            for i in range(0, len(raw_items), batch_size):
                batch = raw_items[i : i + batch_size]
                items_json = json.dumps(batch, ensure_ascii=True)

                try:
                    extracted = llm.generate_json(
                        KEY_FINDINGS_SUMMARY_PROMPT.format(items_json=items_json),
                        system_prompt="You are a pharma diligence analyst. Summarize findings clearly and accurately.",
                    )

                    items = extracted.get("items", [])
                    if not items and isinstance(extracted, dict):
                        items = extracted.get("summaries", [])

                    for item in items:
                        try:
                            item_id = int(item.get("id"))
                            # Accept "summary" or "content" field from LLM
                            summary = (
                                item.get("summary") or item.get("content") or ""
                            ).strip()
                            title = (item.get("title") or "").strip()
                            confidence = item.get("confidence", item.get("importance", "medium"))
                            if summary and confidence != "low":
                                summaries[item_id] = {
                                    "summary": summary,
                                    "title": title,
                                    "confidence": confidence,
                                }
                        except (TypeError, ValueError):
                            continue
                except Exception as e:
                    logger.warning(f"LLM summarization batch failed: {e}")
                    continue

            # Store each summarized finding as a ProjectInsight
            count = 0
            for c in chunks:
                summary_data = summaries.get(c.id)
                metadata = c.chunk_metadata or {}
                section_heading = metadata.get("section_heading", "Key Finding")

                # Use LLM-generated title if available, otherwise clean the section heading
                if summary_data and summary_data.get("title"):
                    display_title = summary_data["title"]
                else:
                    # Clean raw headings: strip "Table: table_12" and "3.2.1.1" prefixes
                    display_title = re.sub(r"^Table:\s*table_\d+$", "Key Finding", section_heading)
                    display_title = re.sub(r"^\d+(\.\d+)+\s*", "", display_title).strip()
                    if not display_title:
                        display_title = "Key Finding"

                # Use summary if available, otherwise clean and truncate raw content
                if summary_data:
                    content = summary_data["summary"]
                    importance = "high" if summary_data["confidence"] == "high" else "medium"
                else:
                    content = _clean_raw_content(c.content[:500])
                    if not content or len(content) < 20:
                        # Skip findings that are just noise after cleaning
                        continue
                    importance = "medium"

                # Strip the [Section Heading] prefix the chunker prepends
                content = re.sub(r"^\[.*?\]\s*", "", content).strip()

                # Skip findings that are just the section heading with no substance
                if not content or len(content) < 30:
                    continue
                content_lower = content.lower().strip().rstrip(".")
                heading_lower = section_heading.lower().strip().rstrip(".")
                if content_lower == heading_lower:
                    continue
                # Also skip if content is just a minor rewording of the heading
                # (e.g. heading words make up most of the content)
                heading_words = set(heading_lower.split())
                content_words = set(content_lower.split())
                if len(content_words) <= 8 and heading_words and content_words.issubset(heading_words | {"and", "the", "of", "for", "in", "a", "an", "is", "are", "with"}):
                    continue

                insight = ProjectInsight(
                    project_id=project_id,
                    category="key_finding",
                    insight_type="finding",
                    title=display_title,
                    content=content,
                    importance=importance,
                    extra_data={
                        "source": source_filename,
                        "page": metadata.get("start_page"),
                        "section_heading": section_heading,
                        "chunk_id": c.id,
                        "chunk_type": c.chunk_type,
                        "source_excerpt": c.content[:300],
                    },
                )
                db.add(insight)
                count += 1

            db.commit()
            logger.info(f"Stored {count} key finding insights for project {project_id}")
            return count

        except Exception as e:
            logger.error(f"Error extracting key findings: {e}")
            db.rollback()
            return 0

        finally:
            db.close()

    def process_file(self, project_file_id: int, project_id: int) -> dict[str, Any]:
        """
        Process a single file through the full pipeline.

        Args:
            project_file_id: ID of the ProjectFile record
            project_id: ID of the project

        Returns:
            Dictionary with processing results
        """
        db = SessionLocal()

        try:
            # Get project file info
            project_file = db.query(ProjectFile).filter(ProjectFile.id == project_file_id).first()
            if not project_file:
                return {"success": False, "error": "Project file not found"}

            # Update status to processing
            self._update_file_status(db, project_file_id, "processing")

            # Create temp file for download
            with tempfile.NamedTemporaryFile(
                suffix=Path(project_file.filename).suffix, delete=False
            ) as tmp_file:
                temp_path = tmp_file.name

            try:
                # Step 1: Download from S3
                logger.info(f"[Step 1/6] Downloading file from S3: {project_file.s3_key}")
                if not self.download_from_s3(project_file.s3_key, temp_path):
                    self._update_file_status(
                        db, project_file_id, "failed", "Failed to download from S3"
                    )
                    return {"success": False, "error": "S3 download failed"}
                logger.info("[Step 1/6] Download complete")

                # Step 2: Parse with Docling
                logger.info(
                    "[Step 2/6] Parsing document with Docling (this may take several minutes for large PDFs on CPU)..."
                )
                try:
                    structured_doc = self.parse_document(temp_path)
                    logger.info(
                        f"[Step 2/6] Parsing complete - {structured_doc.get('metadata', {}).get('page_count', 'unknown')} pages"
                    )
                except Exception as e:
                    self._update_file_status(
                        db, project_file_id, "failed", f"Parsing failed: {str(e)}"
                    )
                    return {"success": False, "error": f"Document parsing failed: {str(e)}"}

                # Step 2.5: User-provided categories are used for insights extraction.
                # If none are provided yet, we skip insights until user tagging.
                categories = project_file.categories or []

                # Step 3: Chunk the document
                logger.info("[Step 3/6] Chunking document...")
                try:
                    chunked_data = self.chunk_document(structured_doc)
                    logger.info(
                        f"[Step 3/6] Chunking complete - {len(chunked_data.get('chunks', []))} chunks created"
                    )
                except Exception as e:
                    self._update_file_status(
                        db, project_file_id, "failed", f"Chunking failed: {str(e)}"
                    )
                    return {"success": False, "error": f"Document chunking failed: {str(e)}"}

                # Extract real document date from PDF metadata
                pdf_date = None
                if project_file.filename.lower().endswith(".pdf"):
                    pdf_date = _extract_pdf_date(temp_path)
                    if pdf_date:
                        logger.info(f"Extracted PDF document date: {pdf_date}")

                # Step 4: Create Document record
                doc = Document(
                    filename=project_file.filename,
                    filepath=project_file.s3_key,
                    doc_type=Path(project_file.filename).suffix.lstrip("."),
                    category="uploaded",
                    page_count=structured_doc.get("metadata", {}).get("page_count", 0),
                    document_date=pdf_date,
                    status="processed",
                )
                db.add(doc)
                db.commit()
                db.refresh(doc)

                # Link document to project file
                project_file.document_id = doc.id
                db.commit()
                logger.info(f"[Step 4/6] Document record created (id={doc.id})")

                # Step 5: Vectorize and store
                logger.info("[Step 5/6] Generating embeddings and storing in vector DB...")
                try:
                    chunk_count = self.vectorize_and_store(
                        chunked_data,
                        project_id=project_id,
                        document_id=doc.id,
                        source=project_file.filename,
                    )
                    logger.info(f"[Step 5/6] Vectorization complete - {chunk_count} chunks stored")
                except Exception as e:
                    self._update_file_status(
                        db, project_file_id, "failed", f"Vectorization failed: {str(e)}"
                    )
                    return {"success": False, "error": f"Vectorization failed: {str(e)}"}

                # Step 6: Extract insights using LLM (only for user-selected categories)
                insights_count = {}
                try:
                    db.refresh(project_file)
                    categories = project_file.categories or []
                    if categories:
                        logger.info(
                            f"Starting LLM insight extraction for project {project_id} "
                            f"with categories: {categories}"
                        )
                        insights_count = self.extract_insights(
                            project_id, project_file.filename, categories=categories
                        )
                        logger.info(f"LLM extraction complete: {insights_count}")
                    else:
                        logger.info(
                            f"Skipping LLM extraction for project {project_id}; "
                            "no categories tagged yet."
                        )
                except Exception as e:
                    # Don't fail the whole pipeline if LLM extraction fails
                    logger.warning(f"[Step 6/6] LLM extraction failed (non-fatal): {e}")
                    insights_count = {"error": str(e)}

                # Step 7: Extract and summarize key findings (only after tagging)
                key_findings_count = 0
                try:
                    if categories:
                        logger.info(f"Starting key findings extraction for project {project_id}...")
                        key_findings_count = self.extract_key_findings(
                            project_id, project_file.filename
                        )
                        logger.info(
                            f"Key findings extraction complete: {key_findings_count} findings"
                        )
                        insights_count["key_finding"] = key_findings_count
                except Exception as e:
                    logger.warning(f"Key findings extraction failed (non-fatal): {e}")

                # Update status to completed
                self._update_file_status(db, project_file_id, "completed")
                logger.info(f"✅ Document processing COMPLETE for file_id={project_file_id}")

                return {
                    "success": True,
                    "document_id": doc.id,
                    "chunk_count": chunk_count,
                    "insights_count": insights_count,
                    "summary": chunked_data.get("summary", {}),
                }

            finally:
                # Clean up temp file
                if os.path.exists(temp_path):
                    os.unlink(temp_path)

        except Exception as e:
            self._update_file_status(db, project_file_id, "failed", str(e))
            return {"success": False, "error": str(e)}

        finally:
            db.close()

    def process_insights_for_file(self, project_file_id: int, project_id: int) -> dict[str, Any]:
        """Run insights extraction for an existing, processed file after tagging."""
        db = SessionLocal()

        try:
            project_file = db.query(ProjectFile).filter(ProjectFile.id == project_file_id).first()
            if not project_file:
                return {"success": False, "error": "Project file not found"}

            categories = project_file.categories or []
            if not categories:
                # Nothing to extract — restore completed status
                if project_file.status == "processing":
                    project_file.status = "completed"
                    db.commit()
                return {"success": False, "skipped": "no_categories"}

            if not project_file.document_id:
                if project_file.status == "processing":
                    project_file.status = "completed"
                    db.commit()
                return {"success": False, "error": "Document not processed yet"}

            insights_count = self.extract_insights(
                project_id, project_file.filename, categories=categories
            )

            key_findings_count = self.extract_key_findings(project_id, project_file.filename)
            insights_count["key_finding"] = key_findings_count

            # Mark file as completed now that insights are extracted
            project_file.status = "completed"
            project_file.processed_at = datetime.utcnow()
            db.commit()

            return {
                "success": True,
                "document_id": project_file.document_id,
                "insights_count": insights_count,
            }
        except Exception as e:
            logger.error(f"Error in process_insights_for_file: {e}")
            # Mark as failed so the UI stops showing "processing"
            try:
                project_file = db.query(ProjectFile).filter(ProjectFile.id == project_file_id).first()
                if project_file and project_file.status == "processing":
                    project_file.status = "failed"
                    project_file.error_message = f"Insights extraction failed: {str(e)}"
                    db.commit()
            except Exception:
                pass
            return {"success": False, "error": str(e)}
        finally:
            db.close()


def process_document_async(project_file_id: int, project_id: int):
    """
    Function to be called from FastAPI BackgroundTasks.
    Processes a document through the full pipeline.
    """
    logger.info(
        f"Starting document processing for project_file_id={project_file_id}, project_id={project_id}"
    )
    try:
        processor = DocumentProcessor()
        result = processor.process_file(project_file_id, project_id)
        logger.info(f"Document processing completed: {result}")
        return result
    except Exception as e:
        logger.exception(f"Document processing failed for project_file_id={project_file_id}: {e}")
        try:
            db = SessionLocal()
            project_file = db.query(ProjectFile).filter(ProjectFile.id == project_file_id).first()
            if project_file and project_file.status not in ("completed", "failed"):
                project_file.status = "failed"
                project_file.error_message = f"Processing crashed: {str(e)}"
                db.commit()
            db.close()
        except Exception as db_error:
            logger.error(f"Failed to update file status after crash: {db_error}")
        return {"success": False, "error": str(e)}


def process_insights_async(project_file_id: int, project_id: int):
    """
    Function to be called from FastAPI BackgroundTasks.
    Runs insights extraction after user tagging.
    """
    processor = DocumentProcessor()
    result = processor.process_insights_for_file(project_file_id, project_id)
    logger.info(f"Insights processing completed: {result}")
    return result
