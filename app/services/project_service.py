from sqlalchemy.orm import Session

from app.db.schema import Project, ProjectFile, Document, Chunk, ProjectInsight
from app.models.chroma_client import ChromaClient
from app.services.s3_service import delete_file as s3_delete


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
    result = []

    for proj in projects:
        # Get molecule phase from project insights if available
        phase = None
        molecule_insight = db.query(ProjectInsight).filter(
            ProjectInsight.project_id == proj.id,
            ProjectInsight.category == "molecule"
        ).first()

        if molecule_insight and molecule_insight.extra_data:
            phase = molecule_insight.extra_data.get("phase")

        result.append({
            "id": proj.id,
            "name": proj.name,
            "description": proj.description,
            "status": proj.status or "active",
            "team_members": proj.team_members or [],
            "phase": phase,
            "created_at": proj.created_at,
            "updated_at": proj.updated_at,
            "file_count": db.query(ProjectFile)
            .filter(ProjectFile.project_id == proj.id)
            .count(),
        })

    return result


def get_project_with_files(db: Session, project_id: int, user_id: str):
    """Get a project with its files. Returns None if not found or not owned."""
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.user_id == user_id,
    ).first()

    if not project:
        return None

    files = db.query(ProjectFile).filter(ProjectFile.project_id == project_id).all()

    # Get molecule phase from project insights if available
    phase = None
    molecule_insight = db.query(ProjectInsight).filter(
        ProjectInsight.project_id == project_id,
        ProjectInsight.category == "molecule"
    ).first()

    if molecule_insight and molecule_insight.extra_data:
        phase = molecule_insight.extra_data.get("phase")

    return {
        "id": project.id,
        "name": project.name,
        "description": project.description,
        "status": project.status or "active",
        "team_members": project.team_members or [],
        "phase": phase,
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
            }
            for f in files
        ],
    }


def verify_project_ownership(db: Session, project_id: int, user_id: str) -> bool:
    """Check whether a project exists and belongs to the given user."""
    return (
        db.query(Project)
        .filter(Project.id == project_id, Project.user_id == user_id)
        .first()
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
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.user_id == user_id,
    ).first()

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

    # Get molecule phase from project insights if available
    phase = None
    molecule_insight = db.query(ProjectInsight).filter(
        ProjectInsight.project_id == project_id,
        ProjectInsight.category == "molecule"
    ).first()

    if molecule_insight and molecule_insight.extra_data:
        phase = molecule_insight.extra_data.get("phase")

    return {
        "id": project.id,
        "name": project.name,
        "description": project.description,
        "status": project.status or "active",
        "team_members": project.team_members or [],
        "phase": phase,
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
    """Get processing status for a file. Returns None if not found."""
    project_file = db.query(ProjectFile).filter(
        ProjectFile.id == file_id,
        ProjectFile.project_id == project_id,
    ).first()

    if not project_file:
        return None

    chunk_count = None
    if project_file.status == "completed" and project_file.document_id:
        chunk_count = (
            db.query(Chunk)
            .filter(Chunk.document_id == project_file.document_id)
            .count()
        )

    return {
        "id": project_file.id,
        "filename": project_file.filename,
        "status": project_file.status,
        "error_message": project_file.error_message,
        "uploaded_at": project_file.uploaded_at,
        "processed_at": project_file.processed_at,
        "chunk_count": chunk_count,
    }


def delete_project_file(db: Session, project_id: int, file_id: int):
    """
    Full deletion of a project file: S3 object, ChromaDB vectors,
    SQLite chunks/document, and the ProjectFile row itself.
    Returns None if the file record doesn't exist.
    """
    project_file = db.query(ProjectFile).filter(
        ProjectFile.id == file_id,
        ProjectFile.project_id == project_id,
    ).first()

    if not project_file:
        return None

    # S3
    try:
        s3_delete(project_file.s3_key)
    except Exception as e:
        print(f"Warning: Failed to delete from S3: {e}")

    # ChromaDB + SQLite chunks / document
    if project_file.document_id:
        try:
            chroma = ChromaClient()
            chunks = db.query(Chunk).filter(
                Chunk.document_id == project_file.document_id
            ).all()
            chroma_ids = [c.chroma_id for c in chunks if c.chroma_id]
            if chroma_ids:
                chroma.delete_chunks(chroma_ids)
        except Exception as e:
            print(f"Warning: Failed to delete from ChromaDB: {e}")

        db.query(Chunk).filter(Chunk.document_id == project_file.document_id).delete()
        db.query(Document).filter(Document.id == project_file.document_id).delete()

    db.delete(project_file)
    db.commit()
    return True
