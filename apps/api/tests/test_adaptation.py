"""Les endpoints d'adaptation en direct (ticket #5), testés avec une base SQLite seedée.

Seam testé : ``POST /api/v1/seance/adapter`` et ``POST /api/v1/seance/adaptation/choisir``.
La session Postgres est remplacée par une session SQLite en mémoire (``dependency_overrides``) ;
le workflow derrière est testé en détail dans ``packages/py/db/tests/test_adapt_session.py``.
"""

import pytest
from api.main import create_app
from api.routers.api.v1 import _caller_token_requis
from api.routers.api.v1.seance import session_db
from db import metadata
from db.models.seance import Seance
from db.seed import seed
from fastapi.testclient import TestClient
from mistralai_capabilities.fastapi.hooks import FastAPIHooks
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, select


@pytest.fixture
def session() -> Session:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    metadata.create_all(engine)
    with Session(engine) as session:
        seed(session)
        yield session


@pytest.fixture
def client(session: Session) -> TestClient:
    from env.telemetry import env as telemetry_env

    telemetry_env.telemetry_enabled = False
    app = create_app(hooks=FastAPIHooks.empty())
    app.dependency_overrides[session_db] = lambda: session
    app.dependency_overrides[_caller_token_requis] = lambda: None
    return TestClient(app)


def _seance_du_jour_choisie(client: TestClient) -> int:
    options = client.post("/api/v1/seance/du-jour", json={}).json()["options"]
    seance_id = options[0]["seance_id"]
    client.post("/api/v1/seance/choisir", json={"seance_id": seance_id})
    return seance_id


def test_du_jour_expose_les_chips_de_blocage_contextuels_a_la_salle(
    client: TestClient, session: Session
) -> None:
    res = client.post("/api/v1/seance/du-jour", json={})

    data = res.json()
    assert "kilter_indisponible" in data["blocages_suggeres"]  # BlocParty est équipée d'un Kilter
    assert "meteo" not in data["blocages_suggeres"]
    assert {"foule", "section_fermee", "fatigue"} <= set(data["blocages_suggeres"])


def test_adapter_kilter_indisponible_propose_un_bloc_alternatif_de_meme_domaine(
    client: TestClient, session: Session
) -> None:
    seance_id = _seance_du_jour_choisie(client)

    res = client.post(
        "/api/v1/seance/adapter", json={"seance_id": seance_id, "blocage": "kilter_indisponible"}
    )

    assert res.status_code == 200
    data = res.json()
    assert data["blocage"] == "kilter_indisponible"
    assert 2 <= len(data["adaptations"]) <= 3
    assert all(a["variable"] for a in data["adaptations"])
    assert "kilter_indisponible" in session.get(Seance, seance_id).blocages


def test_adapter_texte_libre_interprete_en_blocage_canonique(client: TestClient) -> None:
    seance_id = _seance_du_jour_choisie(client)

    res = client.post(
        "/api/v1/seance/adapter", json={"seance_id": seance_id, "texte_libre": "Le kilter est en panne"}
    )

    assert res.status_code == 200
    assert res.json()["blocage"] == "kilter_indisponible"


def test_adapter_fatigue_7_sur_10_reduit_le_volume_meme_structure(client: TestClient) -> None:
    seance_id = _seance_du_jour_choisie(client)

    res = client.post(
        "/api/v1/seance/adapter",
        json={"seance_id": seance_id, "blocage": "fatigue", "niveau_fatigue": 7},
    )

    data = res.json()
    assert 2 <= len(data["adaptations"]) <= 3
    reduit = next((a for a in data["adaptations"] if "3x4" in a["titre"]), None)
    assert reduit is not None
    assert reduit["exercices"] == [
        "Échauffement technique",
        "4x4",
        "Bloc limité sur Kilter",
        "Descente + étirements",
    ]


def test_adaptation_choisir_enregistre_le_choix_dans_la_seance(
    client: TestClient, session: Session
) -> None:
    seance_id = _seance_du_jour_choisie(client)
    adaptations = client.post(
        "/api/v1/seance/adapter", json={"seance_id": seance_id, "blocage": "kilter_indisponible"}
    ).json()["adaptations"]

    res = client.post(
        "/api/v1/seance/adaptation/choisir", json={"seance_id": seance_id, "index": 0}
    )

    assert res.status_code == 200
    data = res.json()
    assert data["adaptation_choisie"] == adaptations[0]["titre"]
    assert data["blocages"] == ["kilter_indisponible"]
    assert session.get(Seance, seance_id).adaptation_choisie == adaptations[0]["titre"]


def test_adaptation_choisir_index_hors_limites_est_refuse(client: TestClient) -> None:
    seance_id = _seance_du_jour_choisie(client)
    client.post(
        "/api/v1/seance/adapter", json={"seance_id": seance_id, "blocage": "foule"}
    )

    with pytest.raises(ValueError, match="hors de 0"):
        client.post(
            "/api/v1/seance/adaptation/choisir", json={"seance_id": seance_id, "index": 99}
        )
