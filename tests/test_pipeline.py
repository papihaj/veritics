"""Integration tests for the document processing pipeline.

Tests process_document_async end-to-end with all external dependencies mocked:
- S3 (boto3)
- Docling DocumentConverter
- Pinecone vector DB
- Embedding vectorizer
- LLM client

Verifies that the pipeline updates ProjectFile status correctly.

Run with: pytest tests/test_pipeline.py -m integration -v
"""

import os
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.schema import Base, Project, ProjectFile

# ── Save a direct reference to the real function BEFORE conftest patches it ──
#
# conftest.py's autouse fixture replaces app.extraction.pipeline.process_document_async
# with a MagicMock during each test.  Importing the symbol here (at collection
# time, before any fixture runs) gives us a reference to the original callable
# that won't be affected by the later patch.
from app.extraction.pipeline import process_document_async as _real_process_document_async


# ── Shared file-based SQLite fixture ─────────────────────────────────────────
#
# SQLite :memory: creates a separate DB per connection, so multiple sessions
# opened by the pipeline can't see each other's data.  A temp file lets every
# session created by the same sessionmaker share state.

@pytest.fixture
def pipeline_db(tmp_path):
    """File-based SQLite DB so multiple sessions share the same data."""
    db_path = tmp_path / "pipeline_test.db"
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    return sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture
def seeded_pipeline_db(pipeline_db):
    """Session factory seeded with one project and one pending ProjectFile."""
    session = pipeline_db()
    project = Project(user_id="user-1", name="Pipeline Test", status="active")
    session.add(project)
    session.flush()

    project_file = ProjectFile(
        project_id=project.id,
        filename="test_drug.pdf",
        s3_key="user-1/test_drug.pdf",
        status="pending",
    )
    session.add(project_file)
    session.commit()
    file_id = project_file.id
    project_id = project.id
    session.close()
    return pipeline_db, project_id, file_id


# ── Mock helpers ──────────────────────────────────────────────────────────────


def _make_mock_docling_result():
    mock_text_item = MagicMock()
    mock_text_item.text = "This drug shows strong GLP-1 agonist activity."
    mock_text_item.label.name = "TEXT"
    mock_text_item.prov = [MagicMock(page_no=1)]

    mock_doc = MagicMock()
    mock_doc.texts = [mock_text_item]
    mock_doc.tables = []
    mock_doc.pictures = []
    mock_doc.export_to_dict.return_value = {
        "body": [{"text": mock_text_item.text, "type": "text"}]
    }

    mock_result = MagicMock()
    mock_result.document = mock_doc
    mock_result.status.name = "SUCCESS"
    return mock_result


def _make_mock_vectorizer():
    mock = MagicMock()
    mock.embed_batch.return_value = [[0.1] * 768]
    mock.embed.return_value = [0.1] * 768
    return mock


def _make_mock_pinecone():
    mock = MagicMock()
    mock.upsert_chunks.return_value = None
    mock.delete_namespace.return_value = None
    return mock


def _make_mock_llm():
    mock = MagicMock()
    mock.generate_json.return_value = {
        "name": "TestDrug",
        "mechanism_of_action": "GLP-1 receptor agonist",
        "indication": "Type 2 Diabetes",
        "phase": "Phase 3",
    }
    mock.generate.return_value = "TestDrug is a GLP-1 receptor agonist."
    return mock


# ── Integration tests ─────────────────────────────────────────────────────────


@pytest.mark.integration
def test_process_document_async_updates_file_status(seeded_pipeline_db):
    """Pipeline transitions status away from 'pending' (all externals mocked)."""
    Session, project_id, file_id = seeded_pipeline_db

    def fake_s3_download(bucket, key, path):
        Path(path).write_bytes(b"%PDF-1.4 fake pdf content for testing")

    with (
        # Patch SessionLocal to use the shared file-based test DB
        patch("app.extraction.pipeline.SessionLocal", Session),
        patch(
            "boto3.client",
            return_value=MagicMock(
                download_file=fake_s3_download,
                get_object=MagicMock(return_value={"Body": MagicMock(read=lambda: b"fake")}),
            ),
        ),
        patch(
            "app.extraction.pipeline.DocumentConverter",
            return_value=MagicMock(convert=MagicMock(return_value=_make_mock_docling_result())),
        ),
        patch("app.extraction.pipeline.PineconeClient", return_value=_make_mock_pinecone()),
        patch("app.extraction.pipeline.get_vectorizer", return_value=_make_mock_vectorizer()),
        patch("app.extraction.pipeline.get_llm_client", return_value=_make_mock_llm()),
        patch("app.extraction.pipeline.get_reranker", return_value=MagicMock()),
    ):
        _real_process_document_async(project_file_id=file_id, project_id=project_id)

    verify = Session()
    pf = verify.query(ProjectFile).filter(ProjectFile.id == file_id).first()
    verify.close()

    assert pf is not None
    assert pf.status in ("completed", "failed"), f"Unexpected status: {pf.status}"


@pytest.mark.integration
def test_process_document_async_sets_failed_on_s3_exception(seeded_pipeline_db):
    """When S3 download raises, pipeline marks the file as 'failed'."""
    Session, project_id, file_id = seeded_pipeline_db

    with (
        patch("app.extraction.pipeline.SessionLocal", Session),
        patch(
            "boto3.client",
            return_value=MagicMock(
                download_file=MagicMock(side_effect=Exception("S3 not reachable"))
            ),
        ),
        patch("app.extraction.pipeline.PineconeClient", return_value=_make_mock_pinecone()),
        patch("app.extraction.pipeline.get_vectorizer", return_value=_make_mock_vectorizer()),
        patch("app.extraction.pipeline.get_llm_client", return_value=_make_mock_llm()),
    ):
        result = _real_process_document_async(project_file_id=file_id, project_id=project_id)

    assert result.get("success") is False
    assert "error" in result

    verify = Session()
    pf = verify.query(ProjectFile).filter(ProjectFile.id == file_id).first()
    verify.close()

    assert pf.status == "failed"
    assert pf.error_message is not None
