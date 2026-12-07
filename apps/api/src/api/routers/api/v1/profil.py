"""Le profil de Paul et la vue d'ensemble du cycle — écran « Cycle & plan macro » (ticket #36).

``GET /api/v1/profil`` lit le ``Profile`` (objectif, N max, N à vue, radar 15 axes, +/−), le module
actif avec le badge du cycle (palier actuel/proposé, récup restante, repos allongé) et le plan
macro avec ses jalons (les revues du lundi coach y vivent, ADR 0003 — ``attentes_lundis`` est
supprimé). ``POST /api/v1/profil`` met à jour le ``Profile`` existant en place : mono-utilisateur
v1, édition du profil existant, pas de création (ADR 0003).
"""

from datetime import date
from typing import Any

from db.accessors.profile import lire_profil, maj_profil, vue_cycle
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session

from .seance import DbSession

router = APIRouter()


class ProfilDTO(BaseModel):
    id: int
    nom: str
    objectif_principal: str
    objectifs_secondaires: list[str]
    n_max: str
    n_a_vue: str
    radar: dict[str, dict[str, int]]
    plus: str
    moins: str


class CycleDTO(BaseModel):
    module_actif: str
    description_module: str
    palier_actuel: str
    palier_propose: str
    recuperation_restante_minutes: int
    repos_allonge: bool


class PlanMacroDTO(BaseModel):
    nom: str
    date_debut: date
    date_fin: date
    jalons: list[dict[str, Any]]
    objectifs: list[str]


class ProfilOverview(BaseModel):
    """La réponse de GET et POST : le profil + le cycle actif + le plan macro."""

    profil: ProfilDTO
    cycle: CycleDTO
    plan_macro: PlanMacroDTO | None


class ProfilModifiable(BaseModel):
    """Les champs éditables du Profile (écran dédié, ADR 0003). Le radar : 4 domaines, 15 axes 0-5."""

    objectif_principal: str
    objectifs_secondaires: list[str] = Field(default_factory=list)
    n_max: str
    n_a_vue: str
    radar: dict[str, dict[str, int]]
    plus: str = ""
    moins: str = ""


def _overview(session: Session) -> ProfilOverview:
    try:
        vue = vue_cycle(session)
        profil = lire_profil(session)
    except ValueError as erreur:
        raise HTTPException(status_code=400, detail=str(erreur)) from erreur
    plan = vue.plan
    return ProfilOverview(
        profil=ProfilDTO(
            id=profil.id,
            nom=profil.nom,
            objectif_principal=profil.objectif_principal,
            objectifs_secondaires=profil.objectifs_secondaires,
            n_max=profil.n_max,
            n_a_vue=profil.n_a_vue,
            radar=profil.radar,
            plus=profil.plus,
            moins=profil.moins,
        ),
        cycle=CycleDTO(
            module_actif=vue.module.nom,
            description_module=vue.module.description,
            palier_actuel=vue.module.palier_actuel,
            palier_propose=vue.palier_propose,
            recuperation_restante_minutes=vue.recuperation_restante_minutes,
            repos_allonge=vue.repos_allonge,
        ),
        plan_macro=(
            PlanMacroDTO(
                nom=plan.nom,
                date_debut=plan.date_debut,
                date_fin=plan.date_fin,
                jalons=plan.jalons,
                objectifs=plan.objectifs,
            )
            if plan is not None
            else None
        ),
    )


@router.get(
    "",
    operation_id="profil_lire",
    summary="Le profil de Paul + le module actif avec son badge + le plan macro et ses jalons",
)
def lire(session: DbSession) -> ProfilOverview:
    return _overview(session)


@router.post(
    "",
    operation_id="profil_modifier",
    summary="Met à jour le Profile existant en place (édition du profil, mono-utilisateur v1)",
)
def modifier(donnees: ProfilModifiable, session: DbSession) -> ProfilOverview:
    try:
        maj_profil(session, **donnees.model_dump())
    except ValueError as erreur:
        raise HTTPException(status_code=400, detail=str(erreur)) from erreur
    return _overview(session)
