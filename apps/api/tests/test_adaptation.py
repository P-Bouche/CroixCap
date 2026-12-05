"""Les endpoints « adaptation d'un blocage » (ticket #5), testés avec une base SQLite seedée.

Seam testé : ``POST /api/v1/seance/blocages`` (chips contextuels à la salle), ``POST
/api/v1/seance/adapter`` (blocage déclaré en texte libre ou via un chip → 2-3 adaptations) et
``POST /api/v1/seance/adaptation`` (choix enregistré dans la ``Seance``). Le workflow derrière est
testé en détail dans ``packages/py/db/tests/test_adapt_session.py``.
"""

import pytest
from api.main import create_app
from api.routers.api.v1 import _caller_token_requis
from api.routers.api.v1.seance import session_db
from db import metadata
from db.models.gym import Gym
from db.seed import seed
from fastapi.testclient import TestClient
from mistralai_capabilities.fastapi.hooks import FastAPIHooks
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, select


@pytest.fixture
def session() -> Session:
    # TestClient exécute la route dans un autre thread : une seule connexion partagée.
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


def _seance_choisie(client: TestClient) -> int:
    options = client.post("/api/v1/seance/du-jour", json={}).json()["options"]
    seance_id = options[0]["seance_id"]
    assert client.post("/api/v1/seance/choisir", json={"seance_id": seance_id}).status_code == 200
    return seance_id


def test_les_chips_sont_contextuels_a_l_equipement_de_la_salle(
    client: TestClient, session: Session
) -> None:
    res = client.post("/api/v1/seance/blocages", json={})

    assert res.status_code == 200
    # BlocParty est équipée d'un Kilter : le chip est proposé, pas celui de la météo.
    assert "kilter" in res.json()["blocages"]
    assert "meteo" not in res.json()["blocages"]

    session.add(Gym(nom="Annot", etat_du_jour={"falaise": True, "kilter_disponible": False}))
    session.commit()

    res_annot = client.post("/api/v1/seance/blocages", json={"gym_nom": "Annot"})

    assert res_annot.status_code == 200
    assert "meteo" in res_annot.json()["blocages"]
    assert "kilter" not in res_annot.json()["blocages"]


def test_le_texte_libre_est_interprete_et_adapter_propose_2_a_3_adaptations(
    client: TestClient, session: Session
) -> None:
    seance_id = _seance_choisie(client)

    res = client.post(
        "/api/v1/seance/adapter",
        json={"seance_id": seance_id, "blocage": "Le Kilter est pris"},
    )

    assert res.status_code == 200
    data = res.json()
    assert data["blocage"] == "kilter"
    assert 2 <= len(data["options"]) <= 3
    assert all("Bloc limité sur Kilter" not in ex for o in data["options"] for ex in o["exercices"])
    for option in data["options"]:
        assert option["variable_changee"]
    # Le blocage déclaré est déjà enregistré dans la séance.
    from db.models.seance import Seance

    assert session.get(Seance, seance_id).blocages == ["kilter"]


def test_un_chip_2_taps_declare_le_blocage_canonique(client: TestClient) -> None:
    seance_id = _seance_choisie(client)

    res = client.post(
        "/api/v1/seance/adapter", json={"seance_id": seance_id, "blocage": "fatigue"}
    )

    assert res.status_code == 200
    assert res.json()["blocage"] == "fatigue"


def test_le_choix_d_adaptation_est_enregistre_dans_la_seance(
    client: TestClient, session: Session
) -> None:
    seance_id = _seance_choisie(client)
    adaptation = client.post(
        "/api/v1/seance/adapter", json={"seance_id": seance_id, "blocage": "kilter"}
    ).json()

    res = client.post(
        "/api/v1/seance/adaptation",
        json={"seance_id": seance_id, "adaptation": adaptation["options"][0]["titre"]},
    )

    assert res.status_code == 200
    assert res.json()["blocages"] == ["kilter"]
    assert res.json()["adaptation_choisie"] == adaptation["options"][0]["titre"]
    from db.models.seance import Seance

    en_base = session.get(Seance, seance_id)
    assert en_base.blocages == ["kilter"]
    assert en_base.adaptation_choisie == adaptation["options"][0]["titre"]


def test_un_blocage_irreconnaissable_est_refuse(client: TestClient) -> None:
    seance_id = _seance_choisie(client)

    res = client.post(
        "/api/v1/seance/adapter", json={"seance_id": seance_id, "blocage": "j'ai faim"}
    )

    assert res.status_code == 422
