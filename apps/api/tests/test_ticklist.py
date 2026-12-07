"""Le carnet de croix exposé par l'API : ``GET/POST /api/v1/ticklist``.

La saisie « via le chat » arrive ici (le chat de l'app appelle ce seam) ; le test vérifie
qu'une croix ou un flash est enregistrée dans ``Ticklist`` et listée, et que toute autre
réalisation est refusée (422), conformément au glossaire.

Hors Postgres : la dépendance de session est remplacée par une SQLite en mémoire enveloppée
dans un adaptateur async minimal.
"""

from collections.abc import Iterator
from datetime import date

import pytest
from api.routers.api.v1.ticklist import get_session
from conftest import build_app
from db import metadata
from db.models.ticklist import Ticklist
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlmodel import Session


class SessionAsync:
    """Enveloppe async minimale d'une ``Session`` synchrone, pour les tests hors Postgres."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, objet: object) -> None:
        self._session.add(objet)

    async def commit(self) -> None:
        self._session.commit()

    async def refresh(self, objet: Ticklist) -> None:
        self._session.refresh(objet)

    async def execute(self, statement):  # type: ignore[no-untyped-def]
        # Interface AsyncSession réelle : pas de .exec() (sinon le 500 lister passe inaperçu).
        return self._session.execute(statement)


@pytest.fixture
def client() -> Iterator[TestClient]:
    # StaticPool : une seule connexion partagée, sinon le thread du TestClient verrait une base vide.
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    metadata.create_all(engine)
    session = Session(engine)

    async def session_sqlite() -> Iterator[SessionAsync]:
        yield SessionAsync(session)

    app = build_app()
    app.dependency_overrides[get_session] = session_sqlite
    with TestClient(app) as test_client:
        yield test_client
    session.close()


def test_saisir_une_croix_via_le_chat_lenregistre_dans_ticklist(
    client: TestClient,
) -> None:
    res = client.post(
        "/api/v1/ticklist",
        json={
            "voie": "La Bleue",
            "lieu": "BlocParty",
            "date": "2026-12-07",
            "realisation": "croix",
            "note": "après 3 essais",
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["voie"] == "La Bleue"
    assert body["realisation"] == "croix"
    assert body["note"] == "après 3 essais"
    assert body["id"] is not None


def test_saisir_un_flash_via_le_chat_lenregistre_dans_ticklist(
    client: TestClient,
) -> None:
    res = client.post(
        "/api/v1/ticklist",
        json={
            "voie": "La Verte",
            "lieu": "Annot",
            "date": "2026-12-06",
            "realisation": "flash",
        },
    )
    assert res.status_code == 200, res.text
    assert res.json()["realisation"] == "flash"


def test_une_realisation_hors_croix_ou_flash_est_refusee(client: TestClient) -> None:
    res = client.post(
        "/api/v1/ticklist",
        json={
            "voie": "La Rouge",
            "lieu": "BlocParty",
            "date": "2026-12-07",
            "realisation": "redpoint",
        },
    )
    assert res.status_code == 422


def test_le_chat_exige_voie_lieu_et_date(client: TestClient) -> None:
    res = client.post("/api/v1/ticklist", json={"realisation": "croix"})
    assert res.status_code == 422


def test_la_liste_du_carnet_est_antichronologique(client: TestClient) -> None:
    client.post(
        "/api/v1/ticklist",
        json={
            "voie": "Ancienne",
            "lieu": "BlocParty",
            "date": "2026-11-01",
            "realisation": "flash",
        },
    )
    client.post(
        "/api/v1/ticklist",
        json={
            "voie": "Recente",
            "lieu": "Annot",
            "date": date(2026, 12, 7).isoformat(),
            "realisation": "croix",
        },
    )
    res = client.get("/api/v1/ticklist")
    assert res.status_code == 200
    entrees = res.json()
    assert [e["voie"] for e in entrees] == ["Recente", "Ancienne"]
    assert entrees[0]["realisation"] == "croix"
    assert entrees[1]["realisation"] == "flash"
