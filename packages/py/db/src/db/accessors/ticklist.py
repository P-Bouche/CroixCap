"""Accessors de ``ticklist`` : le carnet de croix, saisi au fil de l'eau (voie, lieu, date, note).

La distinction du glossaire vit ici : une entrée vaut ``croix`` (redpoint, après travail) ou
``flash`` (du premier essai) — toute autre valeur est refusée, jamais réinterprétée.
"""

from datetime import date

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from ..models.ticklist import Ticklist

REALISATIONS = frozenset({"croix", "flash"})


def nouvelle_entree(
    *, voie: str, lieu: str, date: date, realisation: str, note: str = ""
) -> Ticklist:
    """Construit une entrée du carnet de croix ; lève ``ValueError`` si ``realisation`` n'est ni croix ni flash."""
    if realisation not in REALISATIONS:
        raise ValueError(
            f"réalisation inconnue : {realisation!r} (attendu : croix | flash)"
        )
    return Ticklist(voie=voie, lieu=lieu, date=date, realisation=realisation, note=note)


async def ajouter(session: AsyncSession, entree: Ticklist, *, valider: bool = True) -> Ticklist:
    """Ajoute une entrée, idempotente sur la clé (voie, date) : un rejeu (push Oblyk rejoué,
    double saisie) retourne l'entrée existante sans créer de doublon — le premier enregistrement gagne.
    L'unicité est garantie par la base (UniqueConstraint) : en cas de course entre deux requêtes,
    l'``IntegrityError`` est attrapé et l'entrée existante est retournée.

    ``valider=False`` se contente d'un flush et laisse la transaction à l'appelant (import Oblyk
    en une seule transaction autour de la boucle)."""
    resultat = await session.execute(
        select(Ticklist).where(Ticklist.voie == entree.voie, Ticklist.date == entree.date)
    )
    existante = resultat.scalars().first()
    if existante is not None:
        return existante
    session.add(entree)
    try:
        if valider:
            await session.commit()
            await session.refresh(entree)
        else:
            await session.flush()
    except IntegrityError:
        # Une requête concurrente a inséré la même clé entre le SELECT et le COMMIT/FLUSH.
        await session.rollback()
        resultat = await session.execute(
            select(Ticklist).where(Ticklist.voie == entree.voie, Ticklist.date == entree.date)
        )
        return resultat.scalars().first()
    return entree


async def lister(session: AsyncSession) -> list[Ticklist]:
    """Le carnet de croix, les voies les plus récentes d'abord."""
    resultat = await session.execute(
        select(Ticklist).order_by(Ticklist.date.desc(), Ticklist.id.desc())
    )
    return list(resultat.scalars().all())
