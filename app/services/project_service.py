import logging
import os
from datetime import datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.schema import Chunk, Comment, Document, Project, ProjectFile, ProjectInsight
from app.models.pinecone_client import get_pinecone_client
from app.services.s3_service import delete_file as s3_delete

logger = logging.getLogger(__name__)

# Maximum time a file can be in "pending" or "processing" before considered stale
# Set PROCESSING_TIMEOUT_MINUTES env var to 0 to disable stale file detection.
_processing_timeout_env = os.getenv("PROCESSING_TIMEOUT_MINUTES", "20").strip()
MAX_PROCESSING_TIME_MINUTES = (
    None if _processing_timeout_env in ("", "0") else int(_processing_timeout_env)
)


def _get_molecule_phases_batch(db: Session, project_ids: list[int]) -> dict[int, str | None]:
    """
    Get molecule phases for multiple projects in a single query.
    Returns dict mapping project_id -> phase (or None).
    """
    if not project_ids:
        return {}

    insights = (
        db.query(ProjectInsight)
        .filter(ProjectInsight.project_id.in_(project_ids), ProjectInsight.category == "molecule")
        .all()
    )

    phases = {}
    for insight in insights:
        if insight.extra_data:
            phases[insight.project_id] = insight.extra_data.get("phase")

    return phases


def _get_file_counts_batch(db: Session, project_ids: list[int]) -> dict[int, int]:
    """
    Get file counts for multiple projects in a single query.
    Returns dict mapping project_id -> count.
    """
    if not project_ids:
        return {}

    counts = (
        db.query(ProjectFile.project_id, func.count(ProjectFile.id).label("count"))
        .filter(ProjectFile.project_id.in_(project_ids))
        .group_by(ProjectFile.project_id)
        .all()
    )

    return dict(counts)


def create_project(db: Session, user_id: str, name: str, description: str = None):
    """Create a new project and return its data."""
    project = Project(user_id=user_id, name=name, description=description)
    db.add(project)
    db.commit()
    db.refresh(project)
    return {
        "id": project.id,
        "name": project.name,
        "description": project.description,
        "status": project.status,
        "team_members": project.team_members or [],
        "created_at": project.created_at,
    }


def get_projects(db: Session, user_id: str):
    """Get all projects for a user with file counts and molecule phase."""
    projects = db.query(Project).filter(Project.user_id == user_id).all()

    if not projects:
        return []

    # Batch fetch molecule phases and file counts (2 queries instead of 2N)
    project_ids = [p.id for p in projects]
    phases = _get_molecule_phases_batch(db, project_ids)
    file_counts = _get_file_counts_batch(db, project_ids)

    return [
        {
            "id": proj.id,
            "name": proj.name,
            "description": proj.description,
            "status": proj.status or "active",
            "team_members": proj.team_members or [],
            "phase": phases.get(proj.id),
            "created_at": proj.created_at,
            "updated_at": proj.updated_at,
            "file_count": file_counts.get(proj.id, 0),
        }
        for proj in projects
    ]


def get_project_with_files(db: Session, project_id: int, user_id: str):
    """Get a project with its files. Returns None if not found or not owned."""
    project = (
        db.query(Project)
        .filter(
            Project.id == project_id,
            Project.user_id == user_id,
        )
        .first()
    )

    if not project:
        return None

    files = db.query(ProjectFile).filter(ProjectFile.project_id == project_id).all()
    phases = _get_molecule_phases_batch(db, [project_id])

    # Batch-fetch document dates for all files that have a linked document
    doc_ids = [f.document_id for f in files if f.document_id]
    doc_dates = {}
    if doc_ids:
        docs = db.query(Document.id, Document.document_date).filter(Document.id.in_(doc_ids)).all()
        doc_dates = {d.id: d.document_date for d in docs}

    return {
        "id": project.id,
        "name": project.name,
        "description": project.description,
        "status": project.status or "active",
        "team_members": project.team_members or [],
        "phase": phases.get(project_id),
        "created_at": project.created_at,
        "updated_at": project.updated_at,
        "files": [
            {
                "id": f.id,
                "filename": f.filename,
                "status": f.status,
                "error_message": f.error_message,
                "uploaded_at": f.uploaded_at,
                "processed_at": f.processed_at,
                "categories": f.categories or [],
                "document_date": doc_dates.get(f.document_id) if f.document_id else None,
            }
            for f in files
        ],
    }


def verify_project_ownership(db: Session, project_id: int, user_id: str) -> bool:
    """Check whether a project exists and belongs to the given user."""
    return (
        db.query(Project).filter(Project.id == project_id, Project.user_id == user_id).first()
        is not None
    )


def update_project(
    db: Session,
    project_id: int,
    user_id: str,
    name: str = None,
    description: str = None,
    status: str = None,
    team_members: list = None,
):
    """Update a project's fields. Returns None if not found or not owned."""
    project = (
        db.query(Project)
        .filter(
            Project.id == project_id,
            Project.user_id == user_id,
        )
        .first()
    )

    if not project:
        return None

    if name is not None:
        project.name = name
    if description is not None:
        project.description = description
    if status is not None:
        project.status = status
    if team_members is not None:
        project.team_members = team_members

    db.commit()
    db.refresh(project)

    phases = _get_molecule_phases_batch(db, [project_id])

    return {
        "id": project.id,
        "name": project.name,
        "description": project.description,
        "status": project.status or "active",
        "team_members": project.team_members or [],
        "phase": phases.get(project_id),
        "created_at": project.created_at,
        "updated_at": project.updated_at,
    }


def create_project_file(db: Session, project_id: int, filename: str, s3_key: str):
    """Insert a ProjectFile record. Returns the new row's data."""
    project_file = ProjectFile(
        project_id=project_id,
        filename=filename,
        s3_key=s3_key,
        status="pending",
    )
    db.add(project_file)
    db.commit()
    db.refresh(project_file)
    return {
        "id": project_file.id,
        "filename": project_file.filename,
        "status": project_file.status,
    }


def get_file_status(db: Session, project_id: int, file_id: int):
    """Get processing status for a file. Returns None if not found.

    Also checks for stale files that have been processing for too long
    and marks them as failed to prevent infinite polling.
    """
    project_file = (
        db.query(ProjectFile)
        .filter(
            ProjectFile.id == file_id,
            ProjectFile.project_id == project_id,
        )
        .first()
    )

    if not project_file:
        return None

    # Check for stale processing files and mark them as failed
    # Only check if MAX_PROCESSING_TIME_MINUTES is set (not None)
    if MAX_PROCESSING_TIME_MINUTES and project_file.status in ("pending", "processing"):
        stale_threshold = datetime.utcnow() - timedelta(minutes=MAX_PROCESSING_TIME_MINUTES)
        if project_file.uploaded_at < stale_threshold:
            previous_status = project_file.status
            logger.warning(
                f"File {file_id} has been in '{project_file.status}' status for over "
                f"{MAX_PROCESSING_TIME_MINUTES} minutes. Marking as failed."
            )
            project_file.status = "failed"
            project_file.error_message = (
                f"Processing timeout: file has been in '{previous_status}' "
                f"status for over {MAX_PROCESSING_TIME_MINUTES} minutes"
            )
            db.commit()
            db.refresh(project_file)

    chunk_count = None
    if project_file.status == "completed" and project_file.document_id:
        chunk_count = db.query(Chunk).filter(Chunk.document_id == project_file.document_id).count()

    # Get document_date from linked Document if available
    document_date = None
    if project_file.document_id:
        doc = db.query(Document).filter(Document.id == project_file.document_id).first()
        if doc:
            document_date = doc.document_date

    return {
        "id": project_file.id,
        "filename": project_file.filename,
        "status": project_file.status,
        "error_message": project_file.error_message,
        "uploaded_at": project_file.uploaded_at,
        "processed_at": project_file.processed_at,
        "chunk_count": chunk_count,
        "categories": project_file.categories or [],
        "document_date": document_date,
    }


def delete_project_file(db: Session, project_id: int, file_id: int):
    """
    Full deletion of a project file: S3 object, ChromaDB vectors,
    SQLite chunks/document, and the ProjectFile row itself.
    Returns None if the file record doesn't exist.
    """
    project_file = (
        db.query(ProjectFile)
        .filter(
            ProjectFile.id == file_id,
            ProjectFile.project_id == project_id,
        )
        .first()
    )

    if not project_file:
        return None

    # Prevent deletion while background processing is active (ChromaDB segfault risk)
    if project_file.status in ("pending", "processing"):
        logger.warning(
            f"Skipping ChromaDB cleanup for file {file_id} (status={project_file.status})"
        )
        # Mark as failed so background task stops, then delete DB records only
        project_file.status = "failed"
        project_file.error_message = "Deleted by user during processing"
        db.commit()

    # S3
    try:
        s3_delete(project_file.s3_key)
    except Exception as e:
        logger.warning(f"Failed to delete from S3: {e}")

    # Delete comments referencing this file (FK on project_files.id)
    db.query(Comment).filter(Comment.file_id == file_id).delete()

    # Pinecone + SQLite chunks / document
    if project_file.document_id and project_file.status not in ("pending", "processing"):
        try:
            chunks = db.query(Chunk).filter(Chunk.document_id == project_file.document_id).all()
            chroma_ids = [c.chroma_id for c in chunks if c.chroma_id]
            if chroma_ids:
                chroma = get_pinecone_client()
                # Batch deletes (Pinecone can handle larger batches than ChromaDB)
                for i in range(0, len(chroma_ids), 1000):
                    chroma.delete_chunks(
                        chroma_ids[i : i + 1000], namespace=f"project_{project_id}"
                    )
        except Exception as e:
            logger.warning(f"Failed to delete from Pinecone: {e}")

        db.query(Chunk).filter(Chunk.document_id == project_file.document_id).delete()
        db.query(Document).filter(Document.id == project_file.document_id).delete()

    db.delete(project_file)
    db.commit()
    return True


def reset_file_for_reprocess(db: Session, project_id: int, file_id: int) -> bool:
    """Clear chunks, insights, and document for a file so it can be re-processed.

    Keeps the ProjectFile row and its S3 key intact.
    Returns False if the file is not found.
    """
    project_file = (
        db.query(ProjectFile)
        .filter(ProjectFile.id == file_id, ProjectFile.project_id == project_id)
        .first()
    )
    if not project_file:
        return False

    # Delete Pinecone vectors + SQLite chunks for the old document
    if project_file.document_id:
        try:
            chunks = db.query(Chunk).filter(Chunk.document_id == project_file.document_id).all()
            chroma_ids = [c.chroma_id for c in chunks if c.chroma_id]
            if chroma_ids:
                chroma = get_pinecone_client()
                for i in range(0, len(chroma_ids), 1000):
                    chroma.delete_chunks(
                        chroma_ids[i : i + 1000], namespace=f"project_{project_id}"
                    )
        except Exception as e:
            logger.warning(f"Failed to delete from Pinecone during reprocess: {e}")

        db.query(Chunk).filter(Chunk.document_id == project_file.document_id).delete()
        db.query(Document).filter(Document.id == project_file.document_id).delete()

    # Delete insights for this project (they will be re-extracted)
    db.query(ProjectInsight).filter(ProjectInsight.project_id == project_id).delete()

    # Reset file state
    project_file.document_id = None
    project_file.status = "pending"
    project_file.error_message = None
    project_file.processed_at = None
    db.commit()
    return True


def delete_project(db: Session, project_id: int, user_id: str):
    """
    Delete a project and all associated data:
    - All project files (S3, ChromaDB, SQLite chunks/documents)
    - All project insights
    - The project itself
    Returns None if project doesn't exist or user doesn't own it.
    """
    project = db.query(Project).filter(Project.id == project_id, Project.user_id == user_id).first()

    if not project:
        return None

    # Delete all comments (must go before files due to FK on project_files.id)
    db.query(Comment).filter(Comment.project_id == project_id).delete()

    # Delete all project files (this handles S3, Pinecone, chunks, documents)
    project_files = db.query(ProjectFile).filter(ProjectFile.project_id == project_id).all()
    for pf in project_files:
        delete_project_file(db, project_id, pf.id)

    # Efficiently delete entire namespace from Pinecone (cleanup any remaining vectors)
    try:
        pinecone = get_pinecone_client()
        pinecone.delete_namespace(f"project_{project_id}")
        logger.info(f"Deleted Pinecone namespace for project {project_id}")
    except Exception as e:
        logger.warning(f"Failed to delete Pinecone namespace: {e}")

    # Delete all project insights
    db.query(ProjectInsight).filter(ProjectInsight.project_id == project_id).delete()

    # Delete the project itself
    db.delete(project)
    db.commit()

    logger.info(f"Deleted project {project_id} with {len(project_files)} files")
    return True
