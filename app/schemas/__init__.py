from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class AuthRequest(BaseModel):
    email: str
    password: str


class TeamMember(BaseModel):
    name: str
    initials: str
    email: str | None = None


class ProjectCreate(BaseModel):
    name: str
    description: str | None = None
    status: Literal["active", "review", "completed"] | None = "active"
    team_members: list[TeamMember] | None = None


class ProjectUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    status: Literal["active", "review", "completed"] | None = None
    team_members: list[TeamMember] | None = None


class ProjectResponse(BaseModel):
    id: int
    name: str
    description: str | None
    status: str = "active"
    team_members: list[TeamMember] = []
    phase: str | None = None
    created_at: datetime
    updated_at: datetime | None = None
    file_count: int = 0


class ProjectFileResponse(BaseModel):
    id: int
    filename: str
    status: str
    error_message: str | None
    uploaded_at: datetime
    processed_at: datetime | None


class SearchRequest(BaseModel):
    query: str
    n_results: int = 10
    chunk_type: str | None = None
    project_id: str | None = None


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
    section_heading: str | None
    page: int | None
    source: str | None


class AskQuestionRequest(BaseModel):
    question: str
    section: str | None = None


class Citation(BaseModel):
    source: str | None
    page: int | None


class AskQuestionResponse(BaseModel):
    answer: str
    citations: list[Citation]


class CommentCreate(BaseModel):
    content: str
    category: str
    file_id: int | None = None
    parent_id: int | None = None


class CommentResponse(BaseModel):
    id: int
    project_id: int
    category: str
    file_id: int | None
    parent_id: int | None
    user_id: str
    user_email: str
    content: str
    created_at: datetime
    updated_at: datetime | None
    replies: list[CommentResponse] = []


# ── Decision Support schemas ──────────────────────────────────────────────


class POSDriverResponse(BaseModel):
    description: str
    lr: float
    source_insight_id: int | None = None


class POSResponse(BaseModel):
    overall_pos: float
    phase_pos: dict[str, float]
    base_rate: float
    positive_drivers: list[POSDriverResponse]
    negative_drivers: list[POSDriverResponse]


class RiskDimensionScoreResponse(BaseModel):
    dimension: str
    score: float
    confidence: float
    top_drivers: list[dict]


class PhaseComparisonResponse(BaseModel):
    phase: str
    project_rate: float
    industry_benchmark: float


class DecisionSummaryResponse(BaseModel):
    headline: str
    recommendation: str
    top_positive: list[str]
    top_negative: list[str]


class DecisionSupportResponse(BaseModel):
    status: str
    probability_of_success: POSResponse | None = None
    risk_scores: list[RiskDimensionScoreResponse] | None = None
    overall_risk_score: float | None = None
    regulatory_readiness: float | None = None
    regulatory_milestones: dict[str, bool] | None = None
    data_completeness: float | None = None
    decision_summary: DecisionSummaryResponse | None = None
    phase_comparison: list[PhaseComparisonResponse] | None = None
