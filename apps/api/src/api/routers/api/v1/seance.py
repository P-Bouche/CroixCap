"""Séance du jour : proposition → choix (ticket #3).

``POST /api/v1/seance/du-jour`` fait tourner le workflow ``propose_session`` (état du cycle + plan
macro + état du jour de la salle lus en base) et répond le badge d'état du cycle + les 2-3 options
proposées ; une salle non enregistrée est créée à la volée. ``POST /api/v1/seance/choisir``
enregistre le choix de Paul.

Ticket #5 — adaptation d'un blocage : ``POST /api/v1/seance/blocages`` donne les chips de blocage
contextuels à la salle du jour (équipement déclaré dans ``Gym``) ; ``POST /api/v1/seance/adapter``
déclare le blocage (texte libre du chat interprété en blocage canonique, ou chip 2 taps) et répond
les 2-3 adaptations ; ``POST /api/v1/seance/adaptation`` enregistre le choix dans la ``Seance``.
"""

from collections.abc import Iterator
from typing import Annotated, Any

from db import get_engine
from db.models.gym import Gym
from db.workflows.adapt_session import (
    adapt_session,
    blocages_contextuels,
    choisir_adaptation,
)
from db.workflows.propose_session import choisir_seance, propose_session
from fastapi import APIRouter, Depends, HTTPException, status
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


class BlocagesRequest(BaseModel):
    """Salle du jour (sinon la première enregistrée) — les chips en dépendent."""

    gym_nom: str | None = None


class BlocagesResponse(BaseModel):
    blocages: list[str]


class AdapterRequest(BaseModel):
    """Le blocage en texte libre (le chat) ou son nom canonique (le chip 2 taps)."""

    seance_id: int
    blocage: str


class OptionAdaptationDTO(BaseModel):
    titre: str
    description: str
    variable_changee: str
    exercices: list[str]


class AdaptationResponse(BaseModel):
    blocage: str
    options: list[OptionAdaptationDTO]


class ChoixAdaptationRequest(BaseModel):
    seance_id: int
    adaptation: str


class ChoixAdaptationResponse(BaseModel):
    seance_id: int
    blocages: list[str]
    adaptation_choisie: str


@router.post(
    "/blocages",
    operation_id="blocages_contextuels",
    summary="Les chips de blocage du jour, contextuels à l'équipement de la salle",
)
def blocages_du_jour(request: BlocagesRequest, session: DbSession) -> BlocagesResponse:
    return BlocagesResponse(blocages=blocages_contextuels(session, request.gym_nom))


@router.post(
    "/adapter",
    operation_id="adapter_seance",
    summary="Déclare un blocage sur la séance du jour et propose 2-3 adaptations",
)
def adapter_seance(request: AdapterRequest, session: DbSession) -> AdaptationResponse:
    try:
        adaptation = adapt_session(session, request.seance_id, request.blocage)
    except ValueError as erreur:
        # Un blocage irreconnaissable ou une séance inconnue : rien à adapter.
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(erreur)
        ) from erreur
    return AdaptationResponse(
        blocage=adaptation.blocage,
        options=[OptionAdaptationDTO(**vars(option)) for option in adaptation.options],
    )


@router.post(
    "/adaptation",
    operation_id="choisir_adaptation",
    summary="Enregistre l'adaptation choisie dans la séance",
)
def choisir_adaptation_seance(
    request: ChoixAdaptationRequest, session: DbSession
) -> ChoixAdaptationResponse:
    try:
        seance = choisir_adaptation(session, request.seance_id, request.adaptation)
    except ValueError as erreur:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(erreur)
        ) from erreur
    return ChoixAdaptationResponse(
        seance_id=seance.id,
        blocages=seance.blocages,
        adaptation_choisie=seance.adaptation_choisie,
    )
