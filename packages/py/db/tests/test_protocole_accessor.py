"""L'accessor ``protocole`` : protocole personnel versionné (Vague 4, #80 — docs/PRODUCT.md, Temps 3).

Seam testé : ``db.accessors.protocole`` sur SQLite en mémoire — lecture de la dernière version,
écriture par **nouvelle version** (jamais de mise à jour en place).
"""

from db import metadata
from db.accessors.protocole import enregistrer_protocole, lire_protocole
from db.models.protocole import Protocole
from sqlalchemy import create_engine
from sqlmodel import Session, select

import pytest


@pytest.fixture
def session() -> Session:
    engine = create_engine("sqlite://")
    metadata.create_all(engine)
    with Session(engine) as session:
        yield session


def test_lire_protocole_sans_version_retourne_none(session: Session) -> None:
    """Tant que le protocole n'est pas généré, la lecture renvoie None (l'API traduit en 404)."""
    assert lire_protocole(session) is None


def test_enregistrer_protocole_cree_des_versions_successives_sans_jamais_modifier(session: Session) -> None:
    """Vague 4 (#80) : chaque écriture crée une nouvelle version ; l'historique est conservé."""
    v1 = enregistrer_protocole(
        session, valeurs={"palier_depart": "1"}, provenance={"palier_depart": "test"}
    )
    v2 = enregistrer_protocole(
        session,
        valeurs={"palier_depart": "2", "objectif": "8a en falaise"},
        provenance={"palier_depart": "test", "objectif": "personnel"},
    )

    assert (v1.version, v2.version) == (1, 2)
    assert lire_protocole(session).version == 2
    assert lire_protocole(session).provenance["objectif"] == "personnel"
    # Historique intact : les deux versions sont toujours là.
    assert len(session.exec(select(Protocole)).all()) == 2
