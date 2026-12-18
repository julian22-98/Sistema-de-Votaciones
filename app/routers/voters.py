from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import require_auth
from app.database import get_db
from app.models import Candidate, Voter
from app.pagination import paginate
from app.schemas import Page, VoterCreate, VoterOut

router = APIRouter(prefix="/voters", tags=["Votantes"], dependencies=[Depends(require_auth)])


@router.post("", response_model=VoterOut, status_code=status.HTTP_201_CREATED)
def create_voter(payload: VoterCreate, db: Session = Depends(get_db)):
    email = payload.email.lower()

    if db.scalar(select(Voter).where(func.lower(Voter.email) == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya existe un votante con ese email")

    # Un votante no puede ser candidato (se compara por nombre, sin distinguir mayúsculas).
    if db.scalar(select(Candidate).where(func.lower(Candidate.name) == payload.name.lower())):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Esta persona ya está registrada como candidato"
        )

    voter = Voter(name=payload.name, email=email)
    db.add(voter)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya existe un votante con ese email")
    return voter


@router.get("", response_model=Page[VoterOut])
def list_voters(
    name: str | None = Query(None, description="Filtra por nombre (contiene)"),
    email: str | None = Query(None, description="Filtra por email (contiene)"),
    has_voted: bool | None = Query(None, description="Filtra por estado de voto"),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    stmt = select(Voter).order_by(Voter.id)
    if name:
        stmt = stmt.where(Voter.name.ilike(f"%{name}%"))
    if email:
        stmt = stmt.where(Voter.email.ilike(f"%{email}%"))
    if has_voted is not None:
        stmt = stmt.where(Voter.has_voted == has_voted)
    return paginate(db, stmt, page, page_size)


@router.get("/{voter_id}", response_model=VoterOut)
def get_voter(voter_id: int, db: Session = Depends(get_db)):
    voter = db.get(Voter, voter_id)
    if not voter:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Votante no encontrado")
    return voter


@router.delete("/{voter_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_voter(voter_id: int, db: Session = Depends(get_db)):
    voter = db.get(Voter, voter_id)
    if not voter:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Votante no encontrado")
    if voter.has_voted:
        # Borrarlo alteraría los resultados ya emitidos.
        raise HTTPException(
            status.HTTP_409_CONFLICT, "No se puede eliminar un votante que ya emitió su voto"
        )
    db.delete(voter)
    db.commit()
