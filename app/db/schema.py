from sqlalchemy import create_engine, Column, Integer, String, JSON, DateTime, Text, Float, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime
from app.config import DB_PATH

Base = declarative_base()

class Document(Base):
    __tablename__ = "documents"
    id = Column(Integer, primary_key=True)
    filename = Column(String(255))
    filepath = Column(String(500))
    doc_type = Column(String(50))
    category = Column(String(50))
    upload_time = Column(DateTime, default=datetime.utcnow)
    page_count = Column(Integer)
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

class Chunk(Base):
    __tablename__ = "chunks"
    id = Column(Integer, primary_key=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=True)
    chunk_index = Column(Integer)  # Position in original document
    chunk_type = Column(String(50))  # 'text', 'table', 'key_finding'
    content = Column(Text, nullable=False)
    chunk_metadata = Column(JSON)  # Store section_id, heading, page, tokens, etc.
    
    # Vector storage reference
    chroma_id = Column(String(255))  # ID in Chroma vector store
    embedding_model = Column(String(100))  # Model used for embedding
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    document = relationship("Document", back_populates="chunks")

engine = create_engine(f"sqlite:///{DB_PATH}")
Base.metadata.create_all(engine)
SessionLocal = sessionmaker(bind=engine)
