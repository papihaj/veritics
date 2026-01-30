"""
Document processing pipeline for automatic document ingestion.
Orchestrates: S3 download -> Docling parsing -> Chunking -> Vectorization -> Storage
"""

import os
import json
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional
import boto3
from dotenv import load_dotenv

from docling.document_converter import DocumentConverter

from app.extraction.document_builder import DocumentBuilder
from app.extraction.chunk.chunker import DocumentChunker
from app.extraction.vectorizer import Vectorizer, prepare_chunk_for_embedding
from app.models.chroma_client import ChromaClient
from app.db.schema import SessionLocal, Document, Chunk, ProjectFile
from app.config import EMBEDDING_MODEL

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

    def _get_converter(self) -> DocumentConverter:
        """Lazy load Docling converter."""
        if self.converter is None:
            self.converter = DocumentConverter()
        return self.converter

    def _update_file_status(
        self,
        db,
        project_file_id: int,
        status: str,
        error_message: Optional[str] = None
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
            print(f"Error downloading from S3: {e}")
            return False

    def parse_document(self, file_path: str) -> Dict[str, Any]:
        """Parse document using Docling and return structured output."""
        converter = self._get_converter()
        result = converter.convert(file_path)

        # Convert to structured schema
        builder = DocumentBuilder(result.document.export_to_dict())
        structured_doc = builder.build()

        # Convert to dict format expected by chunker
        return {
            'metadata': {
                'title': structured_doc.metadata.title,
                'authors': structured_doc.metadata.authors,
                'source': structured_doc.metadata.source,
                'page_count': structured_doc.metadata.page_count,
                'created_at': structured_doc.metadata.created_at,
                'parser': structured_doc.metadata.parser,
            },
            'sections': [
                {
                    'id': s.id,
                    'heading': s.heading,
                    'level': s.level,
                    'pages': s.pages,
                    'content_blocks': [
                        {
                            'type': cb.type,
                            'page': cb.page,
                            'order': cb.order,
                            'text': cb.text,
                            'table_id': cb.table_id,
                            'image_id': cb.image_id,
                            'position': cb.position,
                        }
                        for cb in s.content_blocks
                    ],
                    'children': [],
                }
                for s in structured_doc.sections
            ],
            'tables': {
                tid: {
                    'id': t.id,
                    'page': t.page,
                    'caption': t.caption,
                    'structure': t.structure,
                    'raw_markdown': t.raw_markdown,
                    'source': t.source,
                }
                for tid, t in structured_doc.tables.items()
            },
            'images': {
                iid: {
                    'id': i.id,
                    'page': i.page,
                    'role': i.role,
                    'caption': i.caption,
                }
                for iid, i in structured_doc.images.items()
            }
        }

    def chunk_document(self, structured_doc: Dict[str, Any]) -> Dict[str, Any]:
        """Chunk the structured document."""
        chunker = DocumentChunker(chunk_size=500, chunk_overlap=50)
        return chunker.chunk_document(structured_doc)

    def vectorize_and_store(
        self,
        chunked_data: Dict[str, Any],
        project_id: int,
        document_id: int,
        source: str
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
                    chunk_data.get("is_key_finding", False) or
                    chunk_data.get("section_id") in key_finding_section_ids
                )

                chunk_id = f"proj_{project_id}_doc_{document_id}_chunk_{idx}"
                all_chunks.append({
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
                        "source": source
                    }
                })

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
                ids=chroma_ids,
                embeddings=embeddings,
                documents=texts,
                metadatas=chroma_metadatas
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
                    created_at=datetime.utcnow()
                )
                db.add(db_chunk)

            db.commit()
            return len(all_chunks)

        finally:
            db.close()

    def process_file(self, project_file_id: int, project_id: int) -> Dict[str, Any]:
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
                suffix=Path(project_file.filename).suffix,
                delete=False
            ) as tmp_file:
                temp_path = tmp_file.name

            try:
                # Step 1: Download from S3
                if not self.download_from_s3(project_file.s3_key, temp_path):
                    self._update_file_status(db, project_file_id, "failed", "Failed to download from S3")
                    return {"success": False, "error": "S3 download failed"}

                # Step 2: Parse with Docling
                try:
                    structured_doc = self.parse_document(temp_path)
                except Exception as e:
                    self._update_file_status(db, project_file_id, "failed", f"Parsing failed: {str(e)}")
                    return {"success": False, "error": f"Document parsing failed: {str(e)}"}

                # Step 3: Chunk the document
                try:
                    chunked_data = self.chunk_document(structured_doc)
                except Exception as e:
                    self._update_file_status(db, project_file_id, "failed", f"Chunking failed: {str(e)}")
                    return {"success": False, "error": f"Document chunking failed: {str(e)}"}

                # Step 4: Create Document record
                doc = Document(
                    filename=project_file.filename,
                    filepath=project_file.s3_key,
                    doc_type=Path(project_file.filename).suffix.lstrip('.'),
                    category="uploaded",
                    page_count=structured_doc.get("metadata", {}).get("page_count", 0),
                    status="processed"
                )
                db.add(doc)
                db.commit()
                db.refresh(doc)

                # Link document to project file
                project_file.document_id = doc.id
                db.commit()

                # Step 5: Vectorize and store
                try:
                    chunk_count = self.vectorize_and_store(
                        chunked_data,
                        project_id=project_id,
                        document_id=doc.id,
                        source=project_file.filename
                    )
                except Exception as e:
                    self._update_file_status(db, project_file_id, "failed", f"Vectorization failed: {str(e)}")
                    return {"success": False, "error": f"Vectorization failed: {str(e)}"}

                # Update status to completed
                self._update_file_status(db, project_file_id, "completed")

                return {
                    "success": True,
                    "document_id": doc.id,
                    "chunk_count": chunk_count,
                    "summary": chunked_data.get("summary", {})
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
    processor = DocumentProcessor()
    result = processor.process_file(project_file_id, project_id)
    print(f"Document processing completed: {result}")
    return result
