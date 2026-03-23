"""Unit tests for project_service."""

from unittest.mock import MagicMock, patch

import pandas as pd
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.schema import Base, Document, Project, ProjectFile
from app.services import project_service


# ── Test data as DataFrames (seeded into in-memory SQLite in db_session fixture) ──

TEST_PROJECTS_DF = pd.DataFrame([
    {"user_id": "user-1", "name": "P1", "description": "Desc", "status": "active"},
    {"user_id": "user-1", "name": "P2", "description": None, "status": "active"},
    {"user_id": "user-2", "name": "Theirs", "description": None, "status": "active"},
])

TEST_DOCUMENTS_DF = pd.DataFrame([
    {"filename": "a.pdf", "filepath": "x", "doc_type": "pdf", "category": None, "status": "completed"},
])

# project_id/document_id are filled when seeding (use first project / first document id)
TEST_PROJECT_FILES_DF = pd.DataFrame([
    {"filename": "doc.pdf", "s3_key": "user-1/1/doc.pdf", "status": "pending"},
    {"filename": "a.pdf", "s3_key": "user-1/1/a.pdf", "status": "completed"},
])


def _seed_session_from_dfs(session):
    """Insert test data from TEST_*_DF into the session. Returns (project_ids, document_ids)."""
    project_ids = []
    for _, row in TEST_PROJECTS_DF.iterrows():
        p = Project(
            user_id=row["user_id"],
            name=row["name"],
            description=row["description"],
            status=row["status"],
        )
        session.add(p)
        session.flush()
        project_ids.append(p.id)
    doc_ids = []
    for _, row in TEST_DOCUMENTS_DF.iterrows():
        d = Document(
            filename=row["filename"],
            filepath=row["filepath"],
            doc_type=row["doc_type"],
            category=row["category"],
            status=row["status"],
        )
        session.add(d)
        session.flush()
        doc_ids.append(d.id)
    for i, row in TEST_PROJECT_FILES_DF.iterrows():
        pf = ProjectFile(
            project_id=project_ids[0],
            document_id=doc_ids[0] if i == 1 else None,
            filename=row["filename"],
            s3_key=row["s3_key"],
            status=row["status"],
        )
        session.add(pf)
    session.commit()
    return project_ids, doc_ids


@pytest.fixture
def db_session():
    """Create empty in-memory SQLite session for project_service tests."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = Session()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def db_session_seeded():
    """Create in-memory SQLite session seeded from TEST_*_DF at top of file."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = Session()
    try:
        _seed_session_from_dfs(session)
        yield session
    finally:
        session.close()


@pytest.fixture
def mock_externals():
    """Mock S3 and Pinecone for project_service."""
    mock_pinecone = MagicMock()
    mock_pinecone.delete_chunks = MagicMock()
    mock_pinecone.delete_namespace = MagicMock()
    with (
        patch("app.services.project_service.s3_delete", MagicMock()),
        patch("app.services.project_service.get_pinecone_client", return_value=mock_pinecone),
    ):
        yield


def test_create_project_returns_correct_shape(db_session, mock_externals):
    """Create project returns dict with id, name, description, status, created_at."""
    result = project_service.create_project(
        db_session, user_id="user-1", name="Test Project", description="A test"
    )
    assert "id" in result
    assert result["name"] == "Test Project"
    assert result["description"] == "A test"
    assert result["status"] == "active"
    assert "created_at" in result


def test_get_projects_returns_empty_list_when_no_projects(db_session, mock_externals):
    """get_projects returns empty list when user has no projects."""
    result = project_service.get_projects(db_session, user_id="user-1")
    assert result == []


def test_get_projects_returns_projects_with_file_count(db_session, mock_externals):
    """get_projects returns projects with file_count populated."""
    project_service.create_project(db_session, "user-1", "P1", "Desc")
    project_service.create_project(db_session, "user-1", "P2", None)
    projects = project_service.get_projects(db_session, "user-1")
    assert len(projects) == 2
    assert all("file_count" in p for p in projects)
    assert all(p["file_count"] == 0 for p in projects)


def test_get_projects_excludes_other_users_projects(db_session, mock_externals):
    """get_projects returns only projects owned by the given user."""
    project_service.create_project(db_session, "user-1", "Mine", None)
    project_service.create_project(db_session, "user-2", "Theirs", None)
    result = project_service.get_projects(db_session, "user-1")
    assert len(result) == 1
    assert result[0]["name"] == "Mine"


def test_get_projects_returns_seeded_data_from_test_dataframes(db_session_seeded, mock_externals):
    """get_projects returns rows seeded from TEST_PROJECTS_DF."""
    result = project_service.get_projects(db_session_seeded, "user-1")
    assert len(result) == 2
    names = {r["name"] for r in result}
    assert names == {"P1", "P2"}
    assert result[0]["description"] == "Desc" or result[1]["description"] == "Desc"


def test_verify_project_ownership_returns_false_for_nonexistent(db_session, mock_externals):
    """verify_project_ownership returns False when project does not exist."""
    assert project_service.verify_project_ownership(db_session, 99999, "user-1") is False


def test_verify_project_ownership_returns_false_for_wrong_user(db_session, mock_externals):
    """verify_project_ownership returns False when user does not own the project."""
    proj = project_service.create_project(db_session, "user-1", "Mine", None)
    assert project_service.verify_project_ownership(db_session, proj["id"], "user-2") is False


def test_verify_project_ownership_returns_true_for_owner(db_session, mock_externals):
    """verify_project_ownership returns True when user owns the project."""
    proj = project_service.create_project(db_session, "user-1", "Mine", None)
    assert project_service.verify_project_ownership(db_session, proj["id"], "user-1") is True


def test_get_project_with_files_returns_none_for_nonexistent(db_session, mock_externals):
    """get_project_with_files returns None when project does not exist."""
    assert project_service.get_project_with_files(db_session, 99999, "user-1") is None


def test_get_project_with_files_returns_none_for_wrong_user(db_session, mock_externals):
    """get_project_with_files returns None when user does not own the project."""
    proj = project_service.create_project(db_session, "user-1", "Mine", None)
    assert project_service.get_project_with_files(db_session, proj["id"], "user-2") is None


def test_get_project_with_files_returns_project_with_files(db_session, mock_externals):
    """get_project_with_files returns project dict with files list."""
    proj = project_service.create_project(db_session, "user-1", "P1", "Desc")
    project_service.create_project_file(db_session, proj["id"], "doc.pdf", "user-1/1/doc.pdf")
    result = project_service.get_project_with_files(db_session, proj["id"], "user-1")
    assert result is not None
    assert result["name"] == "P1"
    assert "files" in result
    assert len(result["files"]) == 1
    assert result["files"][0]["filename"] == "doc.pdf"


def test_create_project_file_returns_correct_shape(db_session, mock_externals):
    """create_project_file returns dict with id, filename, status."""
    proj = project_service.create_project(db_session, "user-1", "P1", None)
    result = project_service.create_project_file(
        db_session, proj["id"], "report.pdf", "user-1/1/report.pdf"
    )
    assert "id" in result
    assert result["filename"] == "report.pdf"
    assert result["status"] == "pending"


def test_get_file_status_returns_none_for_nonexistent(db_session, mock_externals):
    """get_file_status returns None when file does not exist."""
    proj = project_service.create_project(db_session, "user-1", "P1", None)
    assert project_service.get_file_status(db_session, proj["id"], 99999) is None


def test_get_file_status_returns_status_with_chunk_count_when_completed(db_session, mock_externals):
    """get_file_status includes chunk_count when file is completed with document."""
    proj = project_service.create_project(db_session, "user-1", "P1", None)
    pf = project_service.create_project_file(db_session, proj["id"], "a.pdf", "key")
    doc = Document(filename="a.pdf", filepath="x", doc_type="pdf", status="completed")
    db_session.add(doc)
    db_session.commit()
    db_session.refresh(doc)
    pf_obj = db_session.query(ProjectFile).filter(ProjectFile.id == pf["id"]).first()
    pf_obj.document_id = doc.id
    pf_obj.status = "completed"
    db_session.commit()
    status = project_service.get_file_status(db_session, proj["id"], pf["id"])
    assert status["status"] == "completed"
    assert status["chunk_count"] == 0


def test_delete_project_file_returns_none_for_nonexistent(db_session, mock_externals):
    """delete_project_file returns None when file does not exist."""
    proj = project_service.create_project(db_session, "user-1", "P1", None)
    assert project_service.delete_project_file(db_session, proj["id"], 99999) is None


def test_delete_project_file_removes_file_and_returns_true(db_session, mock_externals):
    """delete_project_file removes the file record and returns True."""
    proj = project_service.create_project(db_session, "user-1", "P1", None)
    pf = project_service.create_project_file(db_session, proj["id"], "a.pdf", "key")
    result = project_service.delete_project_file(db_session, proj["id"], pf["id"])
    assert result is True
    assert project_service.get_file_status(db_session, proj["id"], pf["id"]) is None


def test_delete_project_returns_none_for_nonexistent(db_session, mock_externals):
    """delete_project returns None when project does not exist."""
    assert project_service.delete_project(db_session, 99999, "user-1") is None


def test_delete_project_returns_none_for_wrong_user(db_session, mock_externals):
    """delete_project returns None when user does not own the project."""
    proj = project_service.create_project(db_session, "user-1", "Mine", None)
    assert project_service.delete_project(db_session, proj["id"], "user-2") is None


def test_delete_project_removes_project_and_files(db_session, mock_externals):
    """delete_project removes project and associated files."""
    proj = project_service.create_project(db_session, "user-1", "P1", None)
    pf = project_service.create_project_file(db_session, proj["id"], "a.pdf", "key")
    result = project_service.delete_project(db_session, proj["id"], "user-1")
    assert result is True
    assert project_service.get_project_with_files(db_session, proj["id"], "user-1") is None


def test_reset_file_for_reprocess_returns_false_for_nonexistent(db_session, mock_externals):
    """reset_file_for_reprocess returns False when file does not exist."""
    proj = project_service.create_project(db_session, "user-1", "P1", None)
    assert project_service.reset_file_for_reprocess(db_session, proj["id"], 99999) is False


def test_reset_file_for_reprocess_clears_state(db_session, mock_externals):
    """reset_file_for_reprocess clears document_id and resets status to pending."""
    proj = project_service.create_project(db_session, "user-1", "P1", None)
    pf = project_service.create_project_file(db_session, proj["id"], "a.pdf", "key")
    doc = Document(filename="a.pdf", filepath="x", doc_type="pdf", status="completed")
    db_session.add(doc)
    db_session.commit()
    db_session.refresh(doc)
    pf_obj = db_session.query(ProjectFile).filter(ProjectFile.id == pf["id"]).first()
    pf_obj.document_id = doc.id
    pf_obj.status = "completed"
    db_session.commit()
    result = project_service.reset_file_for_reprocess(db_session, proj["id"], pf["id"])
    assert result is True
    db_session.refresh(pf_obj)
    assert pf_obj.document_id is None
    assert pf_obj.status == "pending"
    assert pf_obj.error_message is None


def test_update_project_returns_none_for_nonexistent(db_session, mock_externals):
    """update_project returns None when project does not exist."""
    assert project_service.update_project(db_session, 99999, "user-1", name="New") is None


def test_update_project_updates_fields(db_session, mock_externals):
    """update_project updates name and description."""
    proj = project_service.create_project(db_session, "user-1", "Old", "Old desc")
    result = project_service.update_project(
        db_session, proj["id"], "user-1", name="New Name", description="New desc"
    )
    assert result["name"] == "New Name"
    assert result["description"] == "New desc"
