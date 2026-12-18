from datetime import datetime
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

T = TypeVar("T")


def _clean(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("no puede estar vacío")
    return value


# ---------- Votantes ----------
class VoterCreate(BaseModel):
    name: str = Field(..., max_length=120, examples=["Ana Gómez"])
    email: EmailStr = Field(..., examples=["ana@example.com"])

    _v_name = field_validator("name")(_clean)


class VoterOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr
    has_voted: bool


# ---------- Candidatos ----------
class CandidateCreate(BaseModel):
    name: str = Field(..., max_length=120, examples=["Carlos Pérez"])
    party: str | None = Field(None, max_length=120, examples=["Partido Azul"])

    _v_name = field_validator("name")(_clean)

    @field_validator("party")
    @classmethod
    def _v_party(cls, v: str | None):
        if v is None:
            return None
        v = v.strip()
        return v or None


class CandidateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    party: str | None
    votes: int


# ---------- Votos ----------
class VoteCreate(BaseModel):
    voter_id: int = Field(..., gt=0)
    candidate_id: int = Field(..., gt=0)


class VoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    voter_id: int
    candidate_id: int
    created_at: datetime


class CandidateStats(BaseModel):
    candidate_id: int
    name: str
    party: str | None
    votes: int
    percentage: float


class VoteStatistics(BaseModel):
    total_votes: int
    total_voters_who_voted: int
    total_registered_voters: int
    participation_percentage: float
    candidates: list[CandidateStats]


# ---------- Paginación ----------
class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    pages: int


# ---------- Auth ----------
class LoginRequest(BaseModel):
    username: str
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
