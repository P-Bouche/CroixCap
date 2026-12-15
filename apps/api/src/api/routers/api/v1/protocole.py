"""Le protocole personnel, artefact versionné (Vague 4, #80 — docs/PRODUCT.md, Temps 3).

``GET /api/v1/protocole`` lit la version courante (dernière version) avec sa provenance ;
``POST /api/v1/protocole`` crée une **nouvelle version** (jamais de mise à jour en place) après
validation par l'utilisateur (ADR 002 : l'utilisateur valide le macro).
"""

from typing import Any

from db.accessors.protocole import enregistrer_protocole, lire_protocole
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlmodel import Session

from .seance import DbSession

router = APIRouter()


class ProtocoleDTO(BaseModel):
    version: int
    valeurs: dict[str, Any]
    provenance: dict[str, Any]
    created_at: str


class ProtocoleModifiable(BaseModel):
    """Nouvelle version du protocole, validée par Paul (chaque valeur porte sa provenance)."""

    valeurs: dict[str, Any]
    provenance: dict[str, Any] = {}


@router.get(
    "/",
    operation_id="lire_protocole",
    summary="Lit la version courante du protocole personnel (dernière version + provenance)",
)
def get_protocole(session: DbSession) -> ProtocoleDTO:
    protocole = lire_protocole(session)
    if protocole is None:
        raise HTTPException(status_code=404, detail="Aucun protocole généré pour l'instant.")
    return ProtocoleDTO(
        version=protocole.version,
        valeurs=protocole.valeurs,
        provenance=protocole.provenance,
        created_at=protocole.created_at.isoformat(),
    )


@router.post(
    "/",
    operation_id="enregistrer_protocole",
    summary="Crée une nouvelle version du protocole personnel (jamais de mise à jour en place)",
)
def post_protocole(request: ProtocoleModifiable, session: DbSession) -> ProtocoleDTO:
    protocole = enregistrer_protocole(
        session, valeurs=request.valeurs, provenance=request.provenance
    )
    return ProtocoleDTO(
        version=protocole.version,
        valeurs=protocole.valeurs,
        provenance=protocole.provenance,
        created_at=protocole.created_at.isoformat(),
    )
