"""Lightweight task wrappers to avoid importing heavy extraction modules on request path."""

import logging

from app.db.schema import ProjectFile, SessionLocal

logger = logging.getLogger(__name__)


def _mark_file_failed(project_file_id: int, error: str) -> None:
    db = SessionLocal()
    try:
        project_file = db.query(ProjectFile).filter(ProjectFile.id == project_file_id).first()
        if project_file and project_file.status not in ("completed", "failed"):
            project_file.status = "failed"
            project_file.error_message = error[:2000]
            db.commit()
    finally:
        db.close()


def process_document_async(project_file_id: int, project_id: int):
    """Import and execute document processing lazily."""
    logger.info(
        "Task wrapper starting document processing: project_file_id=%s project_id=%s",
        project_file_id,
        project_id,
    )
    db = SessionLocal()
    try:
        project_file = db.query(ProjectFile).filter(ProjectFile.id == project_file_id).first()
        if project_file and project_file.status == "pending":
            project_file.status = "processing"
            db.commit()

        from app.extraction.pipeline import process_document_async as _process_document_async

        return _process_document_async(project_file_id=project_file_id, project_id=project_id)
    except Exception as e:
        logger.exception(
            "Task wrapper failed for project_file_id=%s project_id=%s: %s",
            project_file_id,
            project_id,
            e,
        )
        _mark_file_failed(project_file_id, f"Background task failed before pipeline start: {e}")
        return {"success": False, "error": str(e)}
    finally:
        db.close()


def process_insights_async(project_file_id: int, project_id: int):
    """Import and execute insights processing lazily."""
    logger.info(
        "Task wrapper starting insights processing: project_file_id=%s project_id=%s",
        project_file_id,
        project_id,
    )
    try:
        from app.extraction.pipeline import process_insights_async as _process_insights_async

        return _process_insights_async(project_file_id=project_file_id, project_id=project_id)
    except Exception as e:
        logger.exception(
            "Insights task wrapper failed for project_file_id=%s project_id=%s: %s",
            project_file_id,
            project_id,
            e,
        )
        _mark_file_failed(project_file_id, f"Insights task failed before pipeline start: {e}")
        return {"success": False, "error": str(e)}
