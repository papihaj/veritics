from app.db.schema import SessionLocal, Project, ProjectFile, Document, Chunk
from app.models.chroma_client import ChromaClient
from app.services.s3_service import delete_file as s3_delete


def create_project(user_id: str, name: str, description: str = None):
    """Create a new project and return its data."""
    db = SessionLocal()
    try:
        project = Project(user_id=user_id, name=name, description=description)
        db.add(project)
        db.commit()
        db.refresh(project)
        return {
            "id": project.id,
            "name": project.name,
            "description": project.description,
            "created_at": project.created_at,
        }
    finally:
        db.close()


def get_projects(user_id: str):
    """Get all projects for a user with file counts."""
    db = SessionLocal()
    try:
        projects = db.query(Project).filter(Project.user_id == user_id).all()
        return [
            {
                "id": proj.id,
                "name": proj.name,
                "description": proj.description,
                "created_at": proj.created_at,
                "updated_at": proj.updated_at,
                "file_count": db.query(ProjectFile)
                .filter(ProjectFile.project_id == proj.id)
                .count(),
            }
            for proj in projects
        ]
    finally:
        db.close()


def get_project_with_files(project_id: int, user_id: str):
    """Get a project with its files. Returns None if not found or not owned."""
    db = SessionLocal()
    try:
        project = db.query(Project).filter(
            Project.id == project_id,
            Project.user_id == user_id,
        ).first()

        if not project:
            return None

        files = db.query(ProjectFile).filter(ProjectFile.project_id == project_id).all()

        return {
            "id": project.id,
            "name": project.name,
            "description": project.description,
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
    finally:
        db.close()


def verify_project_ownership(project_id: int, user_id: str) -> bool:
    """Check whether a project exists and belongs to the given user."""
    db = SessionLocal()
    try:
        return (
            db.query(Project)
            .filter(Project.id == project_id, Project.user_id == user_id)
            .first()
            is not None
        )
    finally:
        db.close()


def create_project_file(project_id: int, filename: str, s3_key: str):
    """Insert a ProjectFile record. Returns the new row's data."""
    db = SessionLocal()
    try:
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
    finally:
        db.close()


def get_file_status(project_id: int, file_id: int):
    """Get processing status for a file. Returns None if not found."""
    db = SessionLocal()
    try:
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
    finally:
        db.close()


def delete_project_file(project_id: int, file_id: int):
    """
    Full deletion of a project file: S3 object, ChromaDB vectors,
    SQLite chunks/document, and the ProjectFile row itself.
    Returns None if the file record doesn't exist.
    """
    db = SessionLocal()
    try:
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
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
