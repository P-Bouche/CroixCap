"""La synchro du carnet de croix : import/push Oblyk (idempotent, clé voie+date) et export 8a.nu.

Oblyk en push auto (à chaque croix saisie) et import manuel ; 8a.nu en export manuel CSV
(pas d'API publique officielle, design approuvé). Chaque synchro trace une ligne ``Sync``.
"""

import csv
import io
from typing import Annotated

from db.accessors.sync import enregistrer
from db.accessors.ticklist import ajouter, lister, nouvelle_entree
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from starlette.responses import PlainTextResponse

from api.oblyk import ClientOblyk, get_oblyk_client

from .ticklist import Session

router = APIRouter()

Oblyk = Annotated[ClientOblyk, Depends(get_oblyk_client)]


class RapportImport(BaseModel):
    """Bilan d'un import Oblyk : entrées créées, et ascensions déjà au carnet (clé voie+date)."""

    importes: int
    ignores: int


@router.post(
    "/oblyk/import",
    operation_id="sync_oblyk_importer",
    summary="Import initial du carnet de croix depuis l'API Oblyk, idempotent (clé voie+date)",
)
async def importer_oblyk(session: Session, oblyk: Oblyk) -> RapportImport:
    if not oblyk.configure:
        raise HTTPException(
            status_code=503, detail="OBLYK_API_TOKEN non configuré : la synchro Oblyk est désactivée."
        )
    avant = len(await lister(session))
    ascensions = await oblyk.lister_ascensions()
    for ascent in ascensions:
        await ajouter(
            session,
            nouvelle_entree(
                voie=ascent.voie,
                lieu=ascent.lieu,
                date=ascent.date,
                realisation=ascent.realisation,
            ),
            valider=False,  # une seule transaction autour de la boucle, pas un commit par ligne
        )
    await session.commit()
    importes = len(await lister(session)) - avant
    await enregistrer(
        session,
        service="oblyk",
        mode="auto",
        statut="ok",
        details={"importes": importes, "ignores": len(ascensions) - importes},
    )
    return RapportImport(importes=importes, ignores=len(ascensions) - importes)


@router.get(
    "/8anu/export",
    operation_id="sync_8anu_exporter",
    summary="Export manuel du carnet de croix en CSV (style RP/FL) pour 8a.nu",
    response_class=PlainTextResponse,
)
async def exporter_8anu(session: Session) -> Response:
    entrees = await lister(session)
    tampon = io.StringIO()
    writer = csv.writer(tampon)
    writer.writerow(["Date", "Route", "Crag", "Style", "Notes"])
    for entree in entrees:
        writer.writerow(
            [
                entree.date.isoformat(),
                entree.voie,
                entree.lieu,
                "RP" if entree.realisation == "croix" else "FL",
                entree.note,
            ]
        )
    await enregistrer(
        session, service="8a.nu", mode="manuel", statut="ok", details={"lignes": len(entrees)}
    )
    return Response(
        content=tampon.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="carnet-de-croix.csv"'},
    )
