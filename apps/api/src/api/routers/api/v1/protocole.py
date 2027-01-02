"""Le protocole personnel, artefact versionné (Vague 4, #80 — docs/PRODUCT.md, Temps 3).

``GET /api/v1/protocole`` lit la version courante (dernière version) avec sa provenance ;
``POST /api/v1/protocole`` crée une **nouvelle version** (jamais de mise à jour en place) après
validation par l'utilisateur (ADR 002 : l'utilisateur valide le macro).

Lot 1a (ticket #92, AC4) : ``valeurs`` et ``provenance`` ne sont plus du JSON libre — elles
passent par les schémas validés de ``db.contrats.protocole`` (clés connues, contraintes du
produit, chaque valeur porte sa provenance). Un payload hors contrat est refusé avec une erreur
claire (422 sur la forme, 400 sur la règle de provenance) ; une version en base hors contrat est
signalée à la lecture, jamais réinterprétée.
"""

from db.accessors.protocole import enregistrer_protocole, lire_protocole
from db.contrats.commun import Provenance
from db.contrats.protocole import ValeursProtocole
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ValidationError

from .seance import DbSession

router = APIRouter()


class ProtocoleDTO(BaseModel):
    version: int
    valeurs: ValeursProtocole
    provenance: dict[str, Provenance]
    created_at: str


class ProtocoleModifiable(BaseModel):
    """Nouvelle version du protocole, validée par Paul (chaque valeur porte sa provenance)."""

    valeurs: ValeursProtocole
    provenance: dict[str, Provenance] = {}


def _dto(protocole) -> ProtocoleDTO:
    """La lecture passe par le schéma validé : une version hors contrat est signalée, pas lue."""
    try:
        return ProtocoleDTO(
            version=protocole.version,
            valeurs=protocole.valeurs,
            provenance=protocole.provenance,
            created_at=protocole.created_at.isoformat(),
        )
    except ValidationError as erreur:
        raise HTTPException(
            status_code=500,
            detail=(
                f"La version {protocole.version} du protocole en base ne respecte pas le "
                f"contrat de valeurs (Lot 1a, ticket #92) : {erreur}. "
                "Enregistrer une nouvelle version valide."
            ),
        ) from erreur


@router.get(
    "/",
    operation_id="lire_protocole",
    summary="Lit la version courante du protocole personnel (dernière version + provenance)",
    response_model_exclude_none=True,
)
def get_protocole(session: DbSession) -> ProtocoleDTO:
    protocole = lire_protocole(session)
    if protocole is None:
        raise HTTPException(status_code=404, detail="Aucun protocole généré pour l'instant.")
    return _dto(protocole)


@router.post(
    "/",
    operation_id="enregistrer_protocole",
    summary="Crée une nouvelle version du protocole personnel (jamais de mise à jour en place)",
    response_model_exclude_none=True,
)
def post_protocole(request: ProtocoleModifiable, session: DbSession) -> ProtocoleDTO:
    try:
        protocole = enregistrer_protocole(
            session,
            valeurs=request.valeurs.model_dump(mode="json", exclude_none=True),
            provenance={cle: p.value for cle, p in request.provenance.items()},
        )
    except ValueError as erreur:
        # Règle de provenance (chaque valeur porte la sienne) : 400 explicite, jamais un 500.
        raise HTTPException(status_code=400, detail=str(erreur)) from erreur
    return _dto(protocole)
