"""Unit tests for rag_service helpers.

Tests pure functions directly (no Pinecone or LLM calls for most tests).
_search_chunks is tested with a mocked vectorizer + Pinecone client.
"""

from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.schema import Base, Chunk, ProjectFile, ProjectInsight
from app.services.rag_service import (
    _build_chat_queries,
    _filter_stored_insights,
    _get_chatbot_categories,
    _get_project_insight_status,
    _is_boilerplate,
    _is_competitive_content,
    _matches_section,
    _normalize_page,
    _search_chunks,
)


# ── Fixtures ──────────────────────────────────────────────────────────────────


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    try:
        yield session
    finally:
        session.close()


# ── _normalize_page ───────────────────────────────────────────────────────────


def test_normalize_page_none_returns_none():
    assert _normalize_page(None) is None


def test_normalize_page_valid_int():
    assert _normalize_page(5) == 5


def test_normalize_page_string_digit():
    assert _normalize_page("12") == 12


def test_normalize_page_zero_returns_none():
    assert _normalize_page(0) is None


def test_normalize_page_negative_returns_none():
    assert _normalize_page(-1) is None


def test_normalize_page_non_numeric_string_returns_none():
    assert _normalize_page("abc") is None


# ── _is_boilerplate ───────────────────────────────────────────────────────────


def test_is_boilerplate_fda_header():
    assert _is_boilerplate("Center for Drug Evaluation and Research") is True


def test_is_boilerplate_nda_number():
    assert _is_boilerplate("NDA 209637") is True


def test_is_boilerplate_normal_scientific_text():
    assert _is_boilerplate("The drug demonstrated a 50% reduction in tumor size.") is False


def test_is_boilerplate_clinical_result():
    assert _is_boilerplate("Primary endpoint was achieved with p < 0.001.") is False


def test_is_boilerplate_department_header():
    assert _is_boilerplate("Department of Health and Human Services") is True


# ── _is_competitive_content ───────────────────────────────────────────────────


def test_is_competitive_content_competitor_keyword():
    assert _is_competitive_content("Competitive Landscape", "vs. other GLP-1 drugs") is True


def test_is_competitive_content_no_competitive_keywords():
    assert _is_competitive_content("Clinical Results", "Phase 3 trial showed efficacy") is False


def test_is_competitive_content_market_share():
    assert _is_competitive_content(None, "market share analysis shows 30%") is True


# ── _filter_stored_insights ───────────────────────────────────────────────────


def test_filter_stored_insights_empty_list():
    assert _filter_stored_insights([]) == []


def test_filter_stored_insights_keeps_insights_with_content(db):
    ins = ProjectInsight(
        project_id=1, category="clinical", insight_type="highlight",
        content="Phase 3 showed 45% reduction.", importance="high"
    )
    db.add(ins)
    db.commit()
    db.refresh(ins)
    result = _filter_stored_insights([ins])
    assert len(result) == 1


def test_filter_stored_insights_excludes_empty_content(db):
    # content is nullable=False, so use empty string to simulate "no real content"
    ins = ProjectInsight(
        project_id=1, category="clinical", insight_type="highlight",
        content="", importance="high"
    )
    db.add(ins)
    db.commit()
    db.refresh(ins)
    result = _filter_stored_insights([ins])
    assert result == []


# ── _get_project_insight_status ───────────────────────────────────────────────


def test_get_project_insight_status_processing_when_inflight_files(db):
    pf = ProjectFile(project_id=1, filename="doc.pdf", s3_key="k/doc.pdf", status="processing")
    db.add(pf)
    db.commit()
    status = _get_project_insight_status(db, 1)
    assert status == "processing"


def test_get_project_insight_status_awaiting_tags_when_no_tags(db):
    pf = ProjectFile(project_id=2, filename="doc.pdf", s3_key="k/doc.pdf", status="completed")
    db.add(pf)
    db.commit()
    status = _get_project_insight_status(db, 2)
    assert status == "awaiting_tags"


def test_get_project_insight_status_ready_when_tags_set(db):
    pf = ProjectFile(
        project_id=3, filename="doc.pdf", s3_key="k/doc.pdf",
        status="completed", categories=["Clinical"]
    )
    db.add(pf)
    db.commit()
    status = _get_project_insight_status(db, 3)
    assert status == "ready"


# ── _matches_section ──────────────────────────────────────────────────────────


def test_matches_section_empty_section_returns_true():
    assert _matches_section("", "Any Heading") is True


def test_matches_section_none_heading_returns_false():
    assert _matches_section("Clinical", None) is False


def test_matches_section_substring_match():
    assert _matches_section("clinical", "Clinical Trial Results") is True


# ── _build_chat_queries ───────────────────────────────────────────────────────


def test_build_chat_queries_includes_question():
    queries = _build_chat_queries("What is the dosage?", "")
    assert "What is the dosage?" in queries


def test_build_chat_queries_deduplicates():
    queries = _build_chat_queries("risk", "")
    assert len(queries) == len(set(queries))


def test_build_chat_queries_includes_risk_variant_for_risk_question():
    queries = _build_chat_queries("safety risk profile", "")
    assert any("risk" in q.lower() for q in queries)


# ── _get_chatbot_categories ───────────────────────────────────────────────────


def test_get_chatbot_categories_all_sections_returns_all():
    cats = _get_chatbot_categories("All Sections", "what are the risks?")
    assert "clinical" in cats
    assert "regulatory" in cats


def test_get_chatbot_categories_risk_question_adds_risk():
    cats = _get_chatbot_categories("Clinical", "what are the safety risks?")
    assert "risk" in cats


# ── _search_chunks (mocked vectorizer + Pinecone) ────────────────────────────


def test_search_chunks_returns_empty_on_vectorizer_exception():
    mock_vectorizer = MagicMock()
    mock_vectorizer.embed_batch.side_effect = Exception("embedding failed")
    mock_pinecone = MagicMock()

    result = _search_chunks(
        project_id=1,
        queries=["test query"],
        chroma_client=mock_pinecone,
        vectorizer=mock_vectorizer,
    )
    assert result == []


def test_search_chunks_deduplicates_results():
    mock_vectorizer = MagicMock()
    mock_vectorizer.embed_batch.return_value = [[0.1, 0.2, 0.3], [0.4, 0.5, 0.6]]

    # Both queries return the same chunk_id — should be deduplicated
    mock_pinecone = MagicMock()
    mock_pinecone.search.return_value = {
        "ids": [["chunk-1"]],
        "documents": [["content-1"]],
        "metadatas": [["{}"]],
        "distances": [[0.1]],
    }

    result = _search_chunks(
        project_id=1,
        queries=["query1", "query2"],
        chroma_client=mock_pinecone,
        vectorizer=mock_vectorizer,
    )
    chunk_ids = [r["id"] for r in result]
    assert chunk_ids.count("chunk-1") == 1


def test_search_chunks_skips_empty_pinecone_results():
    mock_vectorizer = MagicMock()
    mock_vectorizer.embed_batch.return_value = [[0.1, 0.2]]

    mock_pinecone = MagicMock()
    mock_pinecone.search.return_value = {"ids": [[]], "documents": [[]], "metadatas": [[]], "distances": [[]]}

    result = _search_chunks(
        project_id=1,
        queries=["test"],
        chroma_client=mock_pinecone,
        vectorizer=mock_vectorizer,
    )
    assert result == []
