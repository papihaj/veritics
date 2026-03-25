from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, sessionmaker

from app.core.config import DATABASE_URL, DB_PATH

Base = declarative_base()


class Project(Base):
    """A diligence project containing multiple documents for analysis."""

    __tablename__ = "projects"
    __table_args__ = (Index("ix_projects_user_id", "user_id"),)

    id = Column(Integer, primary_key=True)
    user_id = Column(String(255), nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String(20), default="active")  # active, review, completed
    team_members = Column(
        JSON, nullable=True
    )  # List of team member objects [{name, initials, email}]
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    files = relationship("ProjectFile", back_populates="project", cascade="all, delete-orphan")


class ProjectFile(Base):
    """A file uploaded to a project, tracking processing status."""

    __tablename__ = "project_files"
    __table_args__ = (Index("ix_project_files_project_status", "project_id", "status"),)

    id = Column(Integer, primary_key=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=True)
    filename = Column(String(255), nullable=False)
    s3_key = Column(String(500), nullable=False)
    status = Column(String(20), default="pending")  # pending, processing, completed, failed
    error_message = Column(Text, nullable=True)
    uploaded_at = Column(DateTime, default=datetime.utcnow)
    processed_at = Column(DateTime, nullable=True)
    # Document categories/tags for classification (e.g., ["Clinical", "Regulatory"])
    categories = Column(JSON, nullable=True, default=list)

    # Relationships
    project = relationship("Project", back_populates="files")
    document = relationship("Document")


class Document(Base):
    __tablename__ = "documents"
    id = Column(Integer, primary_key=True)
    filename = Column(String(255))
    filepath = Column(String(500))
    doc_type = Column(String(50))
    category = Column(String(50))
    upload_time = Column(DateTime, default=datetime.utcnow)
    page_count = Column(Integer)
    document_date = Column(DateTime, nullable=True)  # Actual date from PDF metadata
    status = Column(String(20), default="pending")

    # Relationships
    chunks = relationship("Chunk", back_populates="document", cascade="all, delete-orphan")


class Extraction(Base):
    __tablename__ = "extractions"
    id = Column(Integer, primary_key=True)
    document_id = Column(Integer)
    section = Column(String(50))
    data = Column(JSON)
    citations = Column(JSON)
    extracted_at = Column(DateTime, default=datetime.utcnow)


class ProjectInsight(Base):
    """LLM-extracted insights for a project, organized by category."""

    __tablename__ = "project_insights"
    __table_args__ = (
        Index("ix_project_insights_project_category", "project_id", "category"),
        Index("ix_project_insights_project_importance", "project_id", "importance"),
    )

    id = Column(Integer, primary_key=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    category = Column(
        String(50), nullable=False
    )  # clinical, regulatory, manufacturing, ip, commercial, molecule, risk, strategic
    insight_type = Column(String(50), nullable=False)  # highlight, finding, risk, info
    title = Column(String(500), nullable=True)
    content = Column(Text, nullable=False)
    importance = Column(String(20), default="medium")  # high, medium, low
    extra_data = Column(
        JSON, nullable=True
    )  # Additional structured data (source, page, tags, etc.)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    project = relationship("Project")


class Comment(Base):
    """A comment on a project category or document, with optional reply threading."""

    __tablename__ = "comments"
    __table_args__ = (
        Index("ix_comments_project_category", "project_id", "category"),
    )

    id = Column(Integer, primary_key=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    category = Column(String(50), nullable=False)
    file_id = Column(Integer, ForeignKey("project_files.id"), nullable=True)
    parent_id = Column(Integer, ForeignKey("comments.id"), nullable=True)
    user_id = Column(String(255), nullable=False)
    user_email = Column(String(255), nullable=False)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    project = relationship("Project")
    replies = relationship(
        "Comment",
        foreign_keys=[parent_id],
        cascade="all, delete-orphan",
        single_parent=True,
    )


class Chunk(Base):
    __tablename__ = "chunks"
    __table_args__ = (
        Index("ix_chunks_project_key_finding", "project_id", "is_key_finding"),
        Index("ix_chunks_document_id", "document_id"),
    )

    id = Column(Integer, primary_key=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=True)
    chunk_index = Column(Integer)  # Position in original document
    chunk_type = Column(String(50))  # 'text', 'table', 'key_finding'
    content = Column(Text, nullable=False)
    chunk_metadata = Column(JSON)  # Store section_id, heading, page, tokens, etc.
    is_key_finding = Column(Boolean, default=False)

    # Vector storage reference
    chroma_id = Column(String(255))  # ID in Chroma vector store
    embedding_model = Column(String(100))  # Model used for embedding

    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    document = relationship("Document", back_populates="chunks")
    project = relationship("Project")


def _build_database_url() -> str:
    if DATABASE_URL:
        # Render/Postgres URLs are sometimes provided as postgres://
        if DATABASE_URL.startswith("postgres://"):
            return DATABASE_URL.replace("postgres://", "postgresql+psycopg2://", 1)
        return DATABASE_URL
    return f"sqlite:///{DB_PATH}"


DATABASE_CONN_URL = _build_database_url()

engine_kwargs = {"pool_pre_ping": True}
if DATABASE_CONN_URL.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"check_same_thread": False}

engine = create_engine(DATABASE_CONN_URL, **engine_kwargs)
Base.metadata.create_all(engine)
SessionLocal = sessionmaker(bind=engine)
