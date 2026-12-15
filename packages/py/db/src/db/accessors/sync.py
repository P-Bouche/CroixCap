"""Accessors de ``sync`` : une ligne par service (oblyk | 8a.nu), tracée à chaque synchro.

``enregistrer`` fait un upsert sur ``service`` : la ligne existe une fois par service, avec le
dernier horodatage, le statut et les détails (compteurs d'import, erreur…).
"""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from ..models.sync import Sync


async def pour_service(session: AsyncSession, service: str) -> Sync | None:
    resultat = await session.execute(select(Sync).where(Sync.service == service))
    return resultat.scalars().first()


async def enregistrer(
    session: AsyncSession,
    *,
    service: str,
    mode: str,
    statut: str = "ok",
    details: dict[str, Any] | None = None,
) -> Sync:
    """Trace une synchro : crée la ligne du service ou la met à jour, horodatée maintenant (UTC).
    ``service`` est unique en base : en cas d'upsert concurrent, l'``IntegrityError`` est attrapé,
    la ligne existante est relue puis mise à jour."""
    ligne = await pour_service(session, service)
    if ligne is None:
        ligne = Sync(service=service, mode=mode)
        session.add(ligne)
    ligne.mode = mode
    ligne.statut = statut
    ligne.details = details or {}
    ligne.dernier_sync_at = datetime.now(UTC)
    try:
        await session.commit()
    except IntegrityError:
        # Un appel concurrent a créé la ligne entre le SELECT et le COMMIT.
        await session.rollback()
        ligne = await pour_service(session, service)
        ligne.mode = mode
        ligne.statut = statut
        ligne.details = details or {}
        ligne.dernier_sync_at = datetime.now(UTC)
        await session.commit()
    await session.refresh(ligne)
    return ligne
