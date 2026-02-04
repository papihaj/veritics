from pydantic import BaseModel
from typing import Optional, List, Literal
from datetime import datetime


class AuthRequest(BaseModel):
    email: str
    password: str


class TeamMember(BaseModel):
    name: str
    initials: str
    email: Optional[str] = None


class ProjectCreate(BaseModel):
    name: str
    description: Optional[str] = None
    status: Optional[Literal["active", "review", "completed"]] = "active"
    team_members: Optional[List[TeamMember]] = None


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[Literal["active", "review", "completed"]] = None
    team_members: Optional[List[TeamMember]] = None


class ProjectResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    status: str = "active"
    team_members: List[TeamMember] = []
    phase: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    file_count: int = 0


class ProjectFileResponse(BaseModel):
    id: int
    filename: str
    status: str
    error_message: Optional[str]
    uploaded_at: datetime
    processed_at: Optional[datetime]


class SearchRequest(BaseModel):
    query: str
    n_results: int = 10
    chunk_type: Optional[str] = None


class ChunkResponse(BaseModel):
    id: int
    chunk_index: int
    chunk_type: str
    content: str
    chunk_metadata: dict
    chroma_id: str
    embedding_model: str


class KeyFindingResponse(BaseModel):
    id: int
    content: str
    chunk_type: str
    section_heading: Optional[str]
    page: Optional[int]
    source: Optional[str]
