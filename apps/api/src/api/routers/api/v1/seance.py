"""Séance du jour : lecture (GET) / écriture (POST) séparées (ticket #34).

``GET /api/v1/seance/du-jour`` lit l'état du cycle + les options déjà proposées aujourd'hui dans la
salle du jour (repli : salle seed) sans rien créer. ``POST /api/v1/seance/proposer`` fait tourner le
workflow ``propose_session`` (ménage auto des proposées non choisies du même jour, toutes salles) ;
une salle non enregistrée est créée à la volée. ``POST /api/v1/seance/choisir`` pose « choisie »
sur la proposition retenue et « ecartee » sur les autres.
"""

from collections.abc import Iterator
from typing import Annotated, Any

from db import get_sync_engine
from db.models.gym import Gym
from db.workflows.adapt_session import adapt_session, choisir_adaptation
from db.workflows.propose_session import choisir_seance, propose_session, seance_du_jour
from db.workflows.update_cycle_state import enregistrer_cr
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session

router = APIRouter()


def session_db() -> Iterator[Session]:
    """Une session synchrone sur le moteur du package ``db`` (le workflow lit/écrit en synchrone)."""
    with Session(get_sync_engine()) as session:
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
    statut: str = "proposee"


class SeanceDuJourResponse(BaseModel):
    gym_nom: str
    palier_actuel: str
    palier_propose: str
    recuperation_restante_minutes: int
    repos_allonge: bool
    blocages_suggeres: list[str]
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
        blocages_suggeres=proposition.blocages_suggeres,
        options=[OptionSeanceDTO(**vars(option)) for option in proposition.options],
    )


@router.get(
    "/du-jour",
    operation_id="seance_du_jour",
    summary="Lit la séance du jour (badge du cycle + options déjà proposées) sans rien créer",
)
def get_seance_du_jour(session: DbSession) -> SeanceDuJourResponse:
    return _to_dto(seance_du_jour(session))


@router.post(
    "/proposer",
    operation_id="proposer_seance_du_jour",
    summary="Régénère les options de la séance du jour (2-3 propositions) dans le contexte de la salle",
)
def proposer_seance_du_jour(request: PropositionRequest, session: DbSession) -> SeanceDuJourResponse:
    try:
        proposition = propose_session(session, gym_nom=request.gym_nom, etat_du_jour=request.etat_du_jour)
    except ValueError as erreur:
        raise HTTPException(status_code=400, detail=str(erreur)) from erreur
    return _to_dto(proposition)


@router.post(
    "/choisir",
    operation_id="choisir_seance",
    summary="Enregistre le choix de la séance du jour parmi les propositions",
)
def choisir_seance_du_jour(request: ChoixRequest, session: DbSession) -> ChoixResponse:
    try:
        choisie = choisir_seance(session, request.seance_id)
    except ValueError as erreur:
        raise HTTPException(status_code=400, detail=str(erreur)) from erreur
    gym = session.get(Gym, choisie.gym_id)
    return ChoixResponse(seance_id=choisie.id, gym_nom=gym.nom, palier=choisie.palier or "")


class AdapterRequest(BaseModel):
    """Déclaration d'un blocage en direct : canonique (chip) ou texte libre du chat."""

    seance_id: int
    blocage: str | None = None
    texte_libre: str | None = None
    niveau_fatigue: int | None = None


class OptionAdaptationDTO(BaseModel):
    titre: str
    description: str
    variable: str
    exercices: list[str]


class AdaptationResponse(BaseModel):
    seance_id: int
    gym_nom: str
    blocage: str
    blocages_suggeres: list[str]
    adaptations: list[OptionAdaptationDTO]


class ChoixAdaptationRequest(BaseModel):
    seance_id: int
    index: int


class ChoixAdaptationResponse(BaseModel):
    seance_id: int
    adaptation_choisie: str
    blocages: list[str]


class CompteRenduRequest(BaseModel):
    """Le CR rapide d'une séance réalisée (ticket #4) : palier, chutes, pompe par série,
    repos réels, durée, blocages déclarés et adaptation choisie."""

    seance_id: int
    palier: str
    chutes: int = 0
    pompe_par_serie: list[int] = []
    repos_reels_minutes: int | None = None
    duree_minutes: int | None = None
    blocages: list[str] = []
    adaptation_choisie: str = ""


class CompteRenduResponse(BaseModel):
    """Le nouvel état du cycle après le CR, lisible sur le badge de la home."""

    seance_id: int
    statut: str
    palier_avant: str
    palier_apres: str
    repos_allonge: bool
    recuperation_restante_minutes: int


@router.post(
    "/cr",
    operation_id="enregistrer_cr",
    summary="Enregistre le compte rendu d'une séance réalisée et met à jour l'état du cycle",
)
def enregistrer_cr_seance(request: CompteRenduRequest, session: DbSession) -> CompteRenduResponse:
    try:
        etat = enregistrer_cr(
            session,
            seance_id=request.seance_id,
            palier=request.palier,
            chutes=request.chutes,
            pompe_par_serie=request.pompe_par_serie,
            repos_reels_minutes=request.repos_reels_minutes,
            duree_minutes=request.duree_minutes,
            blocages=request.blocages,
            adaptation_choisie=request.adaptation_choisie,
        )
    except ValueError as erreur:
        # Séance inconnue/déjà réalisée, pompe hors 0-10, récup < 48 h : 400 explicite.
        raise HTTPException(status_code=400, detail=str(erreur)) from erreur
    return CompteRenduResponse(**vars(etat))


@router.post(
    "/adapter",
    operation_id="adapt_session",
    summary="Déclare un blocage et propose 2-3 adaptations conformes au cycle (1 variable max)",
)
def adapter_seance(request: AdapterRequest, session: DbSession) -> AdaptationResponse:
    try:
        proposition = adapt_session(
            session,
            seance_id=request.seance_id,
            blocage=request.blocage,
            texte_libre=request.texte_libre,
            niveau_fatigue=request.niveau_fatigue,
        )
    except ValueError as erreur:
        # Texte libre non reconnu, blocage inconnu, séance introuvable : 400 explicite,
        # jamais un échec silencieux côté UI.
        raise HTTPException(status_code=400, detail=str(erreur)) from erreur
    return AdaptationResponse(
        seance_id=proposition.seance_id,
        gym_nom=proposition.gym_nom,
        blocage=proposition.blocage,
        blocages_suggeres=proposition.blocages_suggeres,
        adaptations=[OptionAdaptationDTO(**vars(a)) for a in proposition.adaptations],
    )


@router.post(
    "/adaptation/choisir",
    operation_id="choisir_adaptation",
    summary="Enregistre l'adaptation choisie dans la séance (blocage + adaptation choisie)",
)
def choisir_adaptation_seance(
    request: ChoixAdaptationRequest, session: DbSession
) -> ChoixAdaptationResponse:
    try:
        seance = choisir_adaptation(session, request.seance_id, request.index)
    except ValueError as erreur:
        raise HTTPException(status_code=400, detail=str(erreur)) from erreur
    return ChoixAdaptationResponse(
        seance_id=seance.id,
        adaptation_choisie=seance.adaptation_choisie,
        blocages=seance.blocages,
    )
