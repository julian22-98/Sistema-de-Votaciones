from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import require_auth
from app.database import get_db
from app.models import Candidate, Voter
from app.pagination import paginate
from app.schemas import CandidateCreate, CandidateOut, Page

router = APIRouter(
    prefix="/candidates", tags=["Candidatos"], dependencies=[Depends(require_auth)]
)


@router.post("", response_model=CandidateOut, status_code=status.HTTP_201_CREATED)
def create_candidate(payload: CandidateCreate, db: Session = Depends(get_db)):
    # Un candidato no puede ser votante (se compara por nombre, sin distinguir mayúsculas).
    if db.scalar(select(Voter).where(func.lower(Voter.name) == payload.name.lower())):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Esta persona ya está registrada como votante"
        )
    if db.scalar(select(Candidate).where(func.lower(Candidate.name) == payload.name.lower())):
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya existe un candidato con ese nombre")

    candidate = Candidate(name=payload.name, party=payload.party)
    db.add(candidate)
    db.commit()
    return candidate


@router.get("", response_model=Page[CandidateOut])
def list_candidates(
    name: str | None = Query(None, description="Filtra por nombre (contiene)"),
    party: str | None = Query(None, description="Filtra por partido (contiene)"),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    stmt = select(Candidate).order_by(Candidate.id)
    if name:
        stmt = stmt.where(Candidate.name.ilike(f"%{name}%"))
    if party:
        stmt = stmt.where(Candidate.party.ilike(f"%{party}%"))
    return paginate(db, stmt, page, page_size)


@router.get("/{candidate_id}", response_model=CandidateOut)
def get_candidate(candidate_id: int, db: Session = Depends(get_db)):
    candidate = db.get(Candidate, candidate_id)
    if not candidate:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Candidato no encontrado")
    return candidate


@router.delete("/{candidate_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_candidate(candidate_id: int, db: Session = Depends(get_db)):
    candidate = db.get(Candidate, candidate_id)
    if not candidate:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Candidato no encontrado")
    if candidate.votes > 0:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "No se puede eliminar un candidato que ya recibió votos"
        )
    db.delete(candidate)
    db.commit()
