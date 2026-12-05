"""Séance du jour : proposition → choix (ticket #3).

``POST /api/v1/seance/du-jour`` fait tourner le workflow ``propose_session`` (état du cycle + plan
macro + état du jour de la salle lus en base) et répond le badge d'état du cycle + les 2-3 options
proposées ; une salle non enregistrée est créée à la volée. ``POST /api/v1/seance/choisir``
enregistre le choix de Paul.
"""

from collections.abc import Iterator
from typing import Annotated, Any

from db import get_engine
from db.models.gym import Gym
from db.workflows.propose_session import choisir_seance, propose_session
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlmodel import Session

router = APIRouter()


def session_db() -> Iterator[Session]:
    """Une session synchrone sur le moteur du package ``db`` (le workflow lit/écrit en synchrone)."""
    with Session(get_engine().sync_engine) as session:
        yield session


DbSession = Annotated[Session, Depends(session_db)]


class PropositionRequest(BaseModel):
    """Contexte du chat : une salle non enregistrée (nom + équipement/état du jour) ou rien."""

    gym_nom: str | None = None
    etat_du_jour: dict[str, Any] | None = None


class OptionSeanceDTO(BaseModel):
    titre: str
    description: str
    palier: str
    duree_minutes: int
    exercices: list[str]
    seance_id: int


class SeanceDuJourResponse(BaseModel):
    gym_nom: str
    palier_actuel: str
    palier_propose: str
    recuperation_restante_minutes: int
    repos_allonge: bool
    options: list[OptionSeanceDTO]


class ChoixRequest(BaseModel):
    seance_id: int


class ChoixResponse(BaseModel):
    seance_id: int
    gym_nom: str
    palier: str


def _to_dto(proposition) -> SeanceDuJourResponse:
    return SeanceDuJourResponse(
        gym_nom=proposition.gym_nom,
        palier_actuel=proposition.palier_actuel,
        palier_propose=proposition.palier_propose,
        recuperation_restante_minutes=proposition.recuperation_restante_minutes,
        repos_allonge=proposition.repos_allonge,
        options=[OptionSeanceDTO(**vars(option)) for option in proposition.options],
    )


@router.post(
    "/du-jour",
    operation_id="proposer_seance_du_jour",
    summary="Propose la séance du jour (2-3 options) dans le contexte de la salle",
)
def proposer_seance_du_jour(request: PropositionRequest, session: DbSession) -> SeanceDuJourResponse:
    proposition = propose_session(session, gym_nom=request.gym_nom, etat_du_jour=request.etat_du_jour)
    return _to_dto(proposition)


@router.post(
    "/choisir",
    operation_id="choisir_seance",
    summary="Enregistre le choix de la séance du jour parmi les propositions",
)
def choisir_seance_du_jour(request: ChoixRequest, session: DbSession) -> ChoixResponse:
    choisie = choisir_seance(session, request.seance_id)
    gym = session.get(Gym, choisie.gym_id)
    return ChoixResponse(seance_id=choisie.id, gym_nom=gym.nom, palier=choisie.palier or "")
