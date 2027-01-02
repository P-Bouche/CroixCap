"""Frontière web↔API des contrats de famille (Lot 1a, ticket #92).

Les mesures et les actions d'adaptation de chaque famille physique (resi, force max, puissance,
aérobie/continuité) sont validées ici, à la frontière, par les DTO Pydantic de ``db.contrats``
(union discriminée) — le miroir Zod côté web vit dans ``apps/web/src/contrats/``.

Ces deux points de validation servent la saisie hors-ligne de la PWA (PRODUCT.md : « hors ligne
d'abord ») : un payload collecté sans réseau est re-validé côté API avant toute écriture. Les
écritures métier (séance, CR) les brancheront aux Lots 2-3 ; en Lot 1a ils valident et renvoient
le payload normalisé, sans rien écrire. Un payload invalide est refusé en 422 avec le champ en
erreur — jamais silencieusement corrigé ni réinterprété.
"""

from db.contrats.actions import ActionAdaptation
from db.contrats.mesures import MesuresFamille
from fastapi import APIRouter

router = APIRouter()


@router.post(
    "/mesures/valider",
    operation_id="valider_mesures_famille",
    summary="Valide les mesures d'une famille (union discriminée) et renvoie le payload normalisé",
)
def valider_mesures_famille(mesures: MesuresFamille) -> MesuresFamille:
    """Le payload validé est renvoyé tel quel : la validation EST le traitement (Lot 1a)."""
    return mesures


@router.post(
    "/actions/valider",
    operation_id="valider_action_adaptation",
    summary="Valide une action d'adaptation de famille et renvoie le payload normalisé",
)
def valider_action_adaptation(action: ActionAdaptation) -> ActionAdaptation:
    """Le payload validé est renvoyé tel quel : la validation EST le traitement (Lot 1a)."""
    return action
