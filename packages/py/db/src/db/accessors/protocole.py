"""Accès au ``Protocole`` versionné (Vague 4, #80 — docs/PRODUCT.md, Temps 3).

Lecture : la dernière version. Écriture : toujours une **nouvelle version** (version = max + 1),
jamais de mise à jour en place — le protocole est un artefact versionné, pas un état mutable.
"""

from sqlmodel import Session, select

from ..models.protocole import Protocole


def lire_protocole(session: Session) -> Protocole | None:
    """La version courante du protocole (la plus haute), ou ``None`` si jamais généré."""
    return session.exec(select(Protocole).order_by(Protocole.version.desc())).first()


def enregistrer_protocole(
    session: Session, *, valeurs: dict, provenance: dict
) -> Protocole:
    """Crée une nouvelle version du protocole et la valide (choix personnel de Paul, ADR 002)."""
    courant = lire_protocole(session)
    version = (courant.version + 1) if courant is not None else 1
    protocole = Protocole(version=version, valeurs=valeurs, provenance=provenance)
    session.add(protocole)
    session.commit()
    session.refresh(protocole)
    return protocole
