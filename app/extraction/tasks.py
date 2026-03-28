"""Lightweight task wrappers to avoid importing heavy extraction modules on request path."""

import logging

logger = logging.getLogger(__name__)


def process_document_async(project_file_id: int, project_id: int):
    """Import and execute document processing lazily."""
    from app.extraction.pipeline import process_document_async as _process_document_async

    return _process_document_async(project_file_id=project_file_id, project_id=project_id)


def process_insights_async(project_file_id: int, project_id: int):
    """Import and execute insights processing lazily."""
    from app.extraction.pipeline import process_insights_async as _process_insights_async

    return _process_insights_async(project_file_id=project_file_id, project_id=project_id)
