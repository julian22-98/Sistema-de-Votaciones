from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import require_auth
from app.database import get_db
from app.models import Candidate, Vote, Voter
from app.schemas import CandidateStats, VoteCreate, VoteOut, VoteStatistics

router = APIRouter(prefix="/votes", tags=["Votos"], dependencies=[Depends(require_auth)])


@router.post("", response_model=VoteOut, status_code=status.HTTP_201_CREATED)
def cast_vote(payload: VoteCreate, db: Session = Depends(get_db)):
    voter = db.get(Voter, payload.voter_id)
    if not voter:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Votante no encontrado")

    candidate = db.get(Candidate, payload.candidate_id)
    if not candidate:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Candidato no encontrado")

    if voter.has_voted:
        raise HTTPException(status.HTTP_409_CONFLICT, "El votante ya emitió su voto")

    # Todo ocurre en una sola transacción: o se guardan las 3 cosas o ninguna.
    vote = Vote(voter_id=voter.id, candidate_id=candidate.id)
    db.add(vote)
    voter.has_voted = True
    # Incremento atómico en la BD (evita condiciones de carrera con votes = votes + 1).
    db.execute(
        update(Candidate).where(Candidate.id == candidate.id).values(votes=Candidate.votes + 1)
    )
    try:
        db.commit()
    except IntegrityError:
        # Otra petición concurrente ya registró el voto de este votante (UNIQUE voter_id).
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "El votante ya emitió su voto")
    return vote


@router.get("", response_model=list[VoteOut])
def list_votes(db: Session = Depends(get_db)):
    return db.scalars(select(Vote).order_by(Vote.id)).all()


@router.get("/statistics", response_model=VoteStatistics)
def vote_statistics(db: Session = Depends(get_db)):
    # Se cuentan los votos reales de la tabla `votes` (fuente de verdad).
    counts = dict(db.execute(select(Vote.candidate_id, func.count()).group_by(Vote.candidate_id)).all())
    total_votes = sum(counts.values())
    total_voters = db.scalar(select(func.count()).select_from(Voter)) or 0
    voters_voted = db.scalar(
        select(func.count()).select_from(Voter).where(Voter.has_voted.is_(True))
    ) or 0

    candidates = db.scalars(select(Candidate).order_by(Candidate.id)).all()
    stats = [
        CandidateStats(
            candidate_id=c.id,
            name=c.name,
            party=c.party,
            votes=counts.get(c.id, 0),
            percentage=round(counts.get(c.id, 0) * 100 / total_votes, 2) if total_votes else 0.0,
        )
        for c in candidates
    ]
    stats.sort(key=lambda s: s.votes, reverse=True)

    return VoteStatistics(
        total_votes=total_votes,
        total_voters_who_voted=voters_voted,
        total_registered_voters=total_voters,
        participation_percentage=round(voters_voted * 100 / total_voters, 2) if total_voters else 0.0,
        candidates=stats,
    )
