"""Unit tests for DocumentChunker.

No external dependencies — tiktoken + langchain only.
"""

import pytest

from app.extraction.chunk.chunker import DocumentChunker


# ── Fixtures ─────────────────────────────────────────────────────────────────


@pytest.fixture
def chunker():
    """Small chunk size to force multi-chunk splits in tests."""
    return DocumentChunker(chunk_size=80, chunk_overlap=8)


# ── Helpers ───────────────────────────────────────────────────────────────────


def _section(heading, text, section_id="sec-1", level=1, page=1):
    return {
        "id": section_id,
        "heading": heading,
        "level": level,
        "content_blocks": [{"type": "text", "text": text, "page": page}],
    }


def _table(cells, table_id="t1", page=1):
    """cells: list of (row, col, text)"""
    return {
        "id": table_id,
        "page": page,
        "structure": {
            "table_cells": [
                {"start_row_offset_idx": r, "start_col_offset_idx": c, "text": t}
                for r, c, t in cells
            ]
        },
    }


# ── count_tokens ──────────────────────────────────────────────────────────────


def test_count_tokens_returns_int(chunker):
    assert isinstance(chunker.count_tokens("hello world"), int)


def test_count_tokens_empty_string_is_zero(chunker):
    assert chunker.count_tokens("") == 0


def test_count_tokens_positive_for_nonempty(chunker):
    assert chunker.count_tokens("The quick brown fox") > 0


# ── _format_table ─────────────────────────────────────────────────────────────


def test_format_table_none_returns_empty(chunker):
    assert chunker._format_table(None) == ""


def test_format_table_empty_dict_returns_empty(chunker):
    assert chunker._format_table({}) == ""


def test_format_table_no_cells_returns_empty(chunker):
    table = {"id": "t1", "structure": {"table_cells": []}}
    assert chunker._format_table(table) == ""


def test_format_table_pipe_separator_present(chunker):
    table = _table([(0, 0, "Drug"), (0, 1, "Phase")])
    result = chunker._format_table(table)
    assert "|" in result
    assert "Drug" in result
    assert "Phase" in result


def test_format_table_cells_appear_in_row_col_order(chunker):
    table = _table([(1, 0, "B-row1"), (0, 0, "A-row0")])
    result = chunker._format_table(table)
    assert result.index("A-row0") < result.index("B-row1")


# ── extract_key_findings ──────────────────────────────────────────────────────


def test_extract_key_findings_empty_sections(chunker):
    assert chunker.extract_key_findings([]) == []


def test_extract_key_findings_no_matching_phrase(chunker):
    sec = _section("Introduction", "Some background text. " * 20)
    assert chunker.extract_key_findings([sec]) == []


def test_extract_key_findings_table_of_contents_skipped(chunker):
    sec = _section("Table of Contents", "executive summary " * 20)
    assert chunker.extract_key_findings([sec]) == []


def test_extract_key_findings_appendix_skipped(chunker):
    sec = _section("Appendix A", "primary endpoint results " * 20)
    assert chunker.extract_key_findings([sec]) == []


def test_extract_key_findings_glossary_skipped(chunker):
    sec = _section("Glossary of Terms", "summary of key terms " * 20)
    assert chunker.extract_key_findings([sec]) == []


def test_extract_key_findings_below_min_tokens_excluded(chunker):
    # Under 50 tokens — should be excluded
    sec = _section("Executive Summary", "Too short.")
    assert chunker.extract_key_findings([sec]) == []


def test_extract_key_findings_executive_summary_with_sufficient_content(chunker):
    text = "This compound demonstrates a significant reduction in tumor volume. " * 10
    sec = _section("Executive Summary", text)
    findings = chunker.extract_key_findings([sec])
    assert len(findings) == 1
    assert findings[0]["section_heading"] == "Executive Summary"
    assert findings[0]["section_id"] == "sec-1"
    assert text.strip()[:20] in findings[0]["content"]


def test_extract_key_findings_primary_endpoint_heading(chunker):
    text = "Primary endpoint met with p-value < 0.001 across all cohorts. " * 10
    sec = _section("Primary Endpoint Results", text)
    findings = chunker.extract_key_findings([sec])
    assert len(findings) == 1


def test_extract_key_findings_non_text_blocks_ignored(chunker):
    sec = {
        "id": "sec-1",
        "heading": "Executive Summary",
        "level": 1,
        "content_blocks": [
            {"type": "table_ref", "text": "See Table 1"},
        ],
    }
    assert chunker.extract_key_findings([sec]) == []


# ── chunk_section ─────────────────────────────────────────────────────────────


def test_chunk_section_empty_content_blocks_returns_empty(chunker):
    sec = {"id": "s1", "heading": "Intro", "level": 1, "content_blocks": []}
    assert chunker.chunk_section(sec, 0) == []


def test_chunk_section_whitespace_only_text_returns_empty(chunker):
    sec = _section("Intro", "   \n   \t  ")
    assert chunker.chunk_section(sec, 0) == []


def test_chunk_section_prepends_heading(chunker):
    sec = _section("Safety Results", "Adverse events were minimal in all patients. " * 5)
    chunks = chunker.chunk_section(sec, 0)
    assert len(chunks) > 0
    assert chunks[0].content.startswith("[Safety Results]")


def test_chunk_section_chunk_type_is_text(chunker):
    sec = _section("Methods", "We enrolled 200 patients in the study. " * 5)
    chunks = chunker.chunk_section(sec, 0)
    assert all(c.chunk_type == "text" for c in chunks)


def test_chunk_section_is_key_finding_defaults_false(chunker):
    sec = _section("Methods", "We enrolled 200 patients in the study. " * 5)
    chunks = chunker.chunk_section(sec, 0)
    assert all(c.is_key_finding is False for c in chunks)


def test_chunk_section_long_text_splits_into_multiple_chunks(chunker):
    # Force multi-chunk split with very long text
    long_text = "Detailed pharmacokinetic data were collected. " * 50
    sec = _section("Pharmacokinetics", long_text)
    chunks = chunker.chunk_section(sec, 0)
    assert len(chunks) > 1


# ── chunk_document ────────────────────────────────────────────────────────────


def test_chunk_document_empty_document_zero_chunks(chunker):
    doc = {"sections": [], "tables": {}, "metadata": {}}
    result = chunker.chunk_document(doc)
    assert result["summary"]["total_chunks"] == 0


def test_chunk_document_skips_reviewer_table(chunker):
    reviewer_table = _table([(0, 0, "Reviewer"), (0, 1, "John Smith")])
    doc = {"sections": [], "tables": {"t1": reviewer_table}, "metadata": {}}
    result = chunker.chunk_document(doc)
    assert result["summary"]["table_chunks"] == 0


def test_chunk_document_skips_toc_table(chunker):
    toc_table = {
        "id": "toc",
        "page": 1,
        "structure": {
            "table_cells": [
                {"start_row_offset_idx": 0, "start_col_offset_idx": 0,
                 "text": "Executive Summary............4"},
                {"start_row_offset_idx": 1, "start_col_offset_idx": 0,
                 "text": "Methods....................10"},
                {"start_row_offset_idx": 2, "start_col_offset_idx": 0,
                 "text": "Results...................15"},
            ]
        },
    }
    doc = {"sections": [], "tables": {"toc": toc_table}, "metadata": {}}
    result = chunker.chunk_document(doc)
    assert result["summary"]["table_chunks"] == 0


def test_chunk_document_keeps_legitimate_data_table(chunker):
    data_table = _table([
        (0, 0, "Parameter"), (0, 1, "Value"),
        (1, 0, "IC50"), (1, 1, "0.5 nM"),
        (2, 0, "EC50"), (2, 1, "1.2 nM"),
    ])
    doc = {"sections": [], "tables": {"t1": data_table}, "metadata": {}}
    result = chunker.chunk_document(doc)
    assert result["summary"]["table_chunks"] == 1


def test_chunk_document_marks_key_finding_chunks(chunker):
    long_text = "Significant efficacy observed across all patient cohorts. " * 10
    sec = {
        "id": "exec-summary",
        "heading": "Executive Summary",
        "level": 1,
        "content_blocks": [{"type": "text", "text": long_text, "page": 1}],
    }
    doc = {"sections": [sec], "tables": {}, "metadata": {}}
    result = chunker.chunk_document(doc)
    kf_chunks = [c for c in result["chunks"] if c["is_key_finding"]]
    assert len(kf_chunks) > 0


def test_chunk_document_non_key_section_not_marked(chunker):
    sec = _section("Methods", "We used a randomized controlled design. " * 10)
    doc = {"sections": [sec], "tables": {}, "metadata": {}}
    result = chunker.chunk_document(doc)
    assert all(c["is_key_finding"] is False for c in result["chunks"])


def test_chunk_document_summary_counts_are_consistent(chunker):
    sec = _section("Methods", "We enrolled patients. " * 10)
    data_table = _table([(0, 0, "Dose"), (0, 1, "Response"), (1, 0, "10mg"), (1, 1, "40%")])
    doc = {"sections": [sec], "tables": {"t1": data_table}, "metadata": {}}
    result = chunker.chunk_document(doc)
    s = result["summary"]
    assert s["total_chunks"] == s["text_chunks"] + s["table_chunks"]


def test_chunk_document_metadata_has_required_fields(chunker):
    doc = {"sections": [], "tables": {}, "metadata": {"source": "drug.pdf", "title": "Drug Study"}}
    result = chunker.chunk_document(doc)
    assert "chunked_at" in result["metadata"]
    assert result["metadata"]["source"] == "drug.pdf"
    assert result["metadata"]["title"] == "Drug Study"
