"""Accès au ``Protocole`` versionné (Vague 4, #80 — docs/PRODUCT.md, Temps 3).

Lecture : la dernière version. Écriture : toujours une **nouvelle version** (version = max + 1),
jamais de mise à jour en place — le protocole est un artefact versionné, pas un état mutable.
"""

from sqlmodel import Session, select

from ..contrats.protocole import valider_version_protocole
from ..models.protocole import Protocole


def lire_protocole(session: Session) -> Protocole | None:
    """La version courante du protocole (la plus haute), ou ``None`` si jamais généré."""
    return session.exec(select(Protocole).order_by(Protocole.version.desc())).first()


def enregistrer_protocole(
    session: Session, *, valeurs: dict, provenance: dict
) -> Protocole:
    """Crée une nouvelle version du protocole et la valide (choix personnel de Paul, ADR 002).

    Lot 1a (ticket #92, AC4) : l'écriture passe par le schéma validé — les valeurs sont
    normalisées par ``ValeursProtocole`` et chaque valeur porte sa provenance ; un payload hors
    contrat est refusé (``ValueError`` avec message clair), jamais écrit en JSON libre.
    """
    valeurs_validees, provenance_validee = valider_version_protocole(valeurs, provenance)
    courant = lire_protocole(session)
    version = (courant.version + 1) if courant is not None else 1
    protocole = Protocole(
        version=version,
        valeurs=valeurs_validees.model_dump(mode="json", exclude_none=True),
        provenance={cle: p.value for cle, p in provenance_validee.items()},
    )
    session.add(protocole)
    session.commit()
    session.refresh(protocole)
    return protocole
