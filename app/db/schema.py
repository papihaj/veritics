from sqlalchemy import create_engine, Column, Integer, String, JSON, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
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

class Extraction(Base):
    __tablename__ = "extractions"
    id = Column(Integer, primary_key=True)
    document_id = Column(Integer)
    section = Column(String(50))
    data = Column(JSON)
    citations = Column(JSON)
    extracted_at = Column(DateTime, default=datetime.utcnow)

engine = create_engine(f"sqlite:///{DB_PATH}")
Base.metadata.create_all(engine)
SessionLocal = sessionmaker(bind=engine)
