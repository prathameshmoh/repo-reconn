"""
Pydantic request/response DTOs. No bare dicts should cross service boundaries --
services accept and return these typed models.
"""
from __future__ import annotations

import datetime as dt
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


class Domain(str, Enum):
    AI = "ai"
    MACHINE_LEARNING = "machine-learning"
    WEB_DEVELOPMENT = "web-development"
    MOBILE_DEVELOPMENT = "mobile-development"
    CYBERSECURITY = "cybersecurity"
    DATA_ENGINEERING = "data-engineering"
    DEVOPS_CLOUD = "devops-cloud"
    GAME_DEVELOPMENT = "game-development"
    BLOCKCHAIN = "blockchain"
    EMBEDDED_IOT = "embedded-iot"


class SortOption(str, Enum):
    RELEVANCE = "relevance"
    STARS = "stars"
    RECENTLY_UPDATED = "recently-updated"
    HEALTH = "health"


class SearchFilters(BaseModel):
    language: Optional[str] = None
    min_stars: Optional[int] = Field(default=None, ge=0)
    max_stars: Optional[int] = Field(default=None, ge=0)
    license: Optional[str] = None
    updated_within_days: Optional[int] = Field(default=None, ge=1)
    sort_by: SortOption = SortOption.RELEVANCE


class SearchRequest(BaseModel):
    domain: Domain
    description: str = Field(..., min_length=3, max_length=1000)
    filters: SearchFilters = Field(default_factory=SearchFilters)


class HealthBreakdown(BaseModel):
    recency_score: float
    popularity_score: float
    issue_ratio_score: float
    documentation_score: float
    license_score: float
    archived_penalty: float
    total: float = Field(..., ge=0, le=100)


class RepositoryCard(BaseModel):
    full_name: str
    owner: str
    name: str
    description: Optional[str] = None
    html_url: str
    language: Optional[str] = None
    language_color: Optional[str] = None
    topics: List[str] = Field(default_factory=list)
    stars: int
    forks: int
    open_issues: int
    license_name: Optional[str] = None
    archived: bool = False
    pushed_at: Optional[dt.datetime] = None
    updated_at: Optional[dt.datetime] = None

    similarity_score: float = Field(..., ge=0, le=1)
    composite_score: float = Field(default=0.0, ge=0, le=1)
    health: HealthBreakdown
    explanation: str
    explanation_source: str  # "groq" | "template"
    is_fork: bool = False


class SearchResponse(BaseModel):
    domain: Domain
    query: str
    total_candidates: int
    returned: int
    results: List[RepositoryCard]
    filters_applied: SearchFilters
    warnings: List[str] = Field(default_factory=list)

    # UX: when semantic match quality is low, we still show results (never a
    # dead-end empty page) but label them honestly and suggest a next step.
    is_low_confidence: bool = False
    message: Optional[str] = None
    suggestions: List[str] = Field(default_factory=list)


class DomainInfo(BaseModel):
    id: Domain
    label: str
    topic_qualifiers: List[str]


class HealthCheckResponse(BaseModel):
    status: str
    database_available: bool
    groq_configured: bool
    github_token_configured: bool
    embedding_model: str
