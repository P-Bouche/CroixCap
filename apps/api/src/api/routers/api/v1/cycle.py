"""Fin de cycle : re-scoring obligatoire du radar + recommandation du module suivant (ticket #6).

``POST /api/v1/cycle/fin-de-cycle`` fait tourner le workflow ``db.workflows.end_of_cycle.terminer_cycle``
(workflow ``end_of_cycle_review`` déclenché via le chat) : la transition est bloquée (400) tant que le
radar n'est pas re-neté (15 axes, 4 domaines, 0-5), puis le module suivant est recommandé selon
l'évolution du radar et un nouveau ``PlanMacro`` + ``CycleModule`` sont écrits.
"""

from db.workflows.end_of_cycle import terminer_cycle
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlmodel import Session

from .seance import DbSession

router = APIRouter()


class FinDeCycleRequest(BaseModel):
    """Le radar re-neté par Paul en fin de cycle (obligatoire), ou null pour lire l'état seul."""

    radar: dict[str, dict[str, int]] | None = None


class FinDeCycleResponse(BaseModel):
    cycle_termine: bool
    module_suivant: str | None
    nom_plan_suivant: str | None


@router.post(
    "/fin-de-cycle",
    operation_id="fin_de_cycle_review",
    summary="Termine le cycle : re-scoring du radar obligatoire, recommande le module suivant et met à jour le plan macro",
)
def fin_de_cycle(request: FinDeCycleRequest, session: DbSession) -> FinDeCycleResponse:
    try:
        revue = terminer_cycle(session, radar=request.radar)
    except ValueError as erreur:
        raise HTTPException(status_code=400, detail=str(erreur)) from erreur
    return FinDeCycleResponse(
        cycle_termine=revue.cycle_termine,
        module_suivant=revue.module_suivant,
        nom_plan_suivant=revue.nom_plan_suivant,
    )
