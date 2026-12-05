"""Le carnet de croix (``Ticklist``) : saisie d'une croix ou d'un flash, et vue liste.

C'est le seam qu'appelle la saisie « via le chat » de l'app. La distinction croix (redpoint,
après travail) / flash (du premier essai) est celle du glossaire, refusée sinon (422).
"""

from collections.abc import AsyncIterator
from datetime import date
from typing import Annotated, Literal

from db import get_session_maker
from db.accessors.ticklist import ajouter, lister, nouvelle_entree
from db.models.ticklist import Ticklist
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()


async def get_session() -> AsyncIterator[AsyncSession]:
    async with get_session_maker()() as session:
        yield session


Session = Annotated[AsyncSession, Depends(get_session)]


class SaisieCroix(BaseModel):
    """Une croix ou un flash saisi via le chat : voie, lieu, date, réalisation, note."""

    voie: str
    lieu: str
    date: date
    realisation: Literal["croix", "flash"]
    note: str = ""


@router.post(
    "",
    operation_id="ticklist_creer",
    summary="Enregistrer une croix ou un flash saisi via le chat",
)
async def creer(saisie: SaisieCroix, session: Session) -> Ticklist:
    entree = nouvelle_entree(
        voie=saisie.voie,
        lieu=saisie.lieu,
        date=saisie.date,
        realisation=saisie.realisation,
        note=saisie.note,
    )
    return await ajouter(session, entree)


@router.get(
    "",
    operation_id="ticklist_lister",
    summary="Le carnet de croix, les voies les plus récentes d'abord",
)
async def lister_carnet(session: Session) -> list[Ticklist]:
    return await lister(session)
