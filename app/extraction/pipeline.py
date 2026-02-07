"""
Document processing pipeline for automatic document ingestion.
Orchestrates: S3 download -> Docling parsing -> Chunking -> Vectorization -> Storage
"""

import logging
import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

import boto3
from docling.document_converter import DocumentConverter
from dotenv import load_dotenv

from app.core.config import ALLOW_UNVERIFIED_COMPETITIVE_SOURCES, CREDIBLE_SOURCES, EMBEDDING_MODEL
from app.db.schema import Chunk, Document, ProjectFile, ProjectInsight, SessionLocal
from app.extraction.chunk.chunker import DocumentChunker
from app.extraction.document_builder import DocumentBuilder
from app.extraction.vectorizer import Vectorizer, prepare_chunk_for_embedding
from app.intelligence.grounding import (
    build_chunk_lookup,
    filter_grounded_items,
)
from app.intelligence.llm_client import (
    CLINICAL_EXTRACTION_PROMPT,
    COMMERCIAL_EXTRACTION_PROMPT,
    IP_EXTRACTION_PROMPT,
    MANUFACTURING_EXTRACTION_PROMPT,
    MOLECULE_EXTRACTION_PROMPT,
    REGULATORY_EXTRACTION_PROMPT,
    RISK_EXTRACTION_PROMPT,
    STRATEGIC_EXTRACTION_PROMPT,
    build_context_from_chunks,
    get_llm_client,
)
from app.models.chroma_client import ChromaClient

# Configure logging for pipeline
logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

# Load environment variables
env_path = Path(__file__).parent.parent.parent / ".env"
load_dotenv(env_path)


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

    def _get_vectorizer(self) -> Vectorizer:
        """Lazy load vectorizer."""
        if self.vectorizer is None:
            self.vectorizer = Vectorizer()
        return self.vectorizer

    def _get_chroma_client(self) -> ChromaClient:
        """Lazy load ChromaDB client."""
        if self.chroma_client is None:
            self.chroma_client = ChromaClient()
        return self.chroma_client

    def _get_llm_client(self):
        """Lazy load LLM client."""
        if not hasattr(self, "_llm_client") or self._llm_client is None:
            self._llm_client = get_llm_client()
        return self._llm_client

    def _get_converter(self) -> DocumentConverter:
        """Lazy load Docling converter."""
        if self.converter is None:
            self.converter = DocumentConverter()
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
        chunker = DocumentChunker(chunk_size=500, chunk_overlap=50)
        return chunker.chunk_document(structured_doc)

    def vectorize_and_store(
        self, chunked_data: dict[str, Any], project_id: int, document_id: int, source: str
    ) -> int:
        """
        Generate embeddings and store chunks in ChromaDB and SQLite.
        Returns the number of chunks stored.
        """
        vectorizer = self._get_vectorizer()
        chroma_client = self._get_chroma_client()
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

            # Store in ChromaDB
            chroma_client.add_chunks(
                ids=chroma_ids, embeddings=embeddings, documents=texts, metadatas=chroma_metadatas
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

    def extract_insights(self, project_id: int, source_filename: str) -> dict[str, int]:
        """
        Run LLM extraction for all categories and store insights in database.
        This is called after document processing to extract structured insights.

        Returns:
            Dictionary with count of insights extracted per category
        """
        vectorizer = self._get_vectorizer()
        chroma_client = self._get_chroma_client()
        llm = self._get_llm_client()
        db = SessionLocal()

        # Clear existing insights for this project to avoid duplicates on re-processing
        try:
            deleted_count = (
                db.query(ProjectInsight).filter(ProjectInsight.project_id == project_id).delete()
            )
            db.commit()
            if deleted_count > 0:
                logger.info(f"Cleared {deleted_count} existing insights for project {project_id}")
        except Exception as e:
            logger.warning(f"Failed to clear existing insights: {e}")
            db.rollback()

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

        insights_count = {}

        try:
            for category, config in extraction_categories.items():
                try:
                    # Search for relevant chunks
                    relevant_chunks = []
                    seen_ids = set()

                    for query in config["queries"]:
                        try:
                            results = chroma_client.search_by_text(
                                query_text=query,
                                vectorizer=vectorizer,
                                n_results=5,
                                where={"project_id": str(project_id)},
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
                        insights_count[category] = 0
                        continue

                    # Sort by relevance and take top chunks
                    relevant_chunks.sort(key=lambda x: x["distance"])
                    top_chunks = relevant_chunks[:15]

                    # Build context
                    context = build_context_from_chunks(top_chunks)

                    # Run LLM extraction
                    prompt = config["prompt"].format(context=context)
                    extracted_data = llm.generate_json(
                        prompt, system_prompt=config["system_prompt"]
                    )

                    # Handle molecule specially (single object, not array)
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
                        valid_molecule = (
                            bool(extracted_data)
                            and extracted_data.get("name")
                            and source_chunk_ids
                            and all(cid in chunk_lookup for cid in source_chunk_ids)
                        )
                        if valid_molecule:
                            # Store molecule info as a single insight
                            insight = ProjectInsight(
                                project_id=project_id,
                                category="molecule",
                                insight_type="info",
                                title=extracted_data.get("name", "Drug Information"),
                                content=f"Mechanism: {extracted_data.get('mechanism_of_action', 'Not specified')}. "
                                f"Target: {extracted_data.get('target', 'Not specified')}. "
                                f"Indication: {extracted_data.get('indication', 'Not specified')}.",
                                importance="high",
                                extra_data={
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
                                    "source_chunk_ids": source_chunk_ids,
                                    "source": source_filename,
                                },
                            )
                            db.add(insight)
                            insights_count[category] = 1
                        else:
                            insights_count[category] = 0
                        continue

                    # Get items from extracted data
                    items = extracted_data.get(config["result_key"], [])
                    logger.info(f"[{category}] LLM returned {len(items)} raw items")
                    require_credible = category in ("commercial", "strategic")
                    # Use strict quote matching only for categories that need source verification
                    # Clinical, regulatory, manufacturing, IP, risk are from the source document
                    strict_quotes = category in ("commercial", "strategic")
                    items = filter_grounded_items(
                        items,
                        top_chunks,
                        require_credible_sources=require_credible,
                        credible_sources=CREDIBLE_SOURCES,
                        allow_unverified_sources=ALLOW_UNVERIFIED_COMPETITIVE_SOURCES,
                        strict_quote_matching=strict_quotes,
                    )
                    logger.info(f"[{category}] After grounding filter: {len(items)} items")

                    # Store each item as an insight
                    count = 0
                    for item in items[:10]:  # Limit to 10 per category
                        content = item.get("content", item.get("description", ""))
                        if not content:
                            continue

                        title = item.get(
                            "title", item.get("category", f"{category.title()} Finding")
                        )

                        insight = ProjectInsight(
                            project_id=project_id,
                            category=category,
                            insight_type=config["insight_type"],
                            title=title[:500] if title else None,
                            content=content,
                            importance=item.get(
                                "importance", item.get("severity", "medium")
                            ).lower(),
                            extra_data={
                                "source": source_filename,
                                "trial_phase": item.get("trial_phase"),
                                "endpoint": item.get("endpoint_type"),
                                "result": item.get("result"),
                                "statistical_significance": item.get("statistical_significance"),
                                "patient_population": item.get("patient_population"),
                                "evidence": item.get("evidence"),
                                "mitigation": item.get("mitigation"),
                                "actionable_insight": item.get("actionable_insight"),
                                "tags": item.get("tags", []),
                                "evidence_quotes": item.get("evidence_quotes", []),
                                "source_chunk_ids": item.get("source_chunk_ids", []),
                            },
                        )
                        db.add(insight)
                        count += 1

                    insights_count[category] = count

                except Exception as e:
                    logger.error(f"LLM extraction error for {category}: {e}")
                    insights_count[category] = 0

            db.commit()
            return insights_count

        except Exception as e:
            logger.error(f"Error in extract_insights: {e}")
            db.rollback()
            return insights_count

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

                # Step 4: Create Document record
                doc = Document(
                    filename=project_file.filename,
                    filepath=project_file.s3_key,
                    doc_type=Path(project_file.filename).suffix.lstrip("."),
                    category="uploaded",
                    page_count=structured_doc.get("metadata", {}).get("page_count", 0),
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

                # Step 6: Extract insights using LLM
                insights_count = {}
                try:
                    logger.info(
                        "[Step 6/6] Extracting insights with LLM (this may take a while)..."
                    )
                    insights_count = self.extract_insights(project_id, project_file.filename)
                    logger.info(f"[Step 6/6] LLM extraction complete: {insights_count}")
                except Exception as e:
                    # Don't fail the whole pipeline if LLM extraction fails
                    logger.warning(f"[Step 6/6] LLM extraction failed (non-fatal): {e}")
                    insights_count = {"error": str(e)}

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
        # Try to mark file as failed if possible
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
