"""Les endpoints « séance du jour » (proposition → choix), testés avec une base SQLite seedée.

Seam testé : ``POST /api/v1/seance/du-jour`` et ``POST /api/v1/seance/choisir``. La session Postgres est
remplacée par une session SQLite en mémoire (``dependency_overrides``) ; le workflow derrière est
testé en détail dans ``packages/py/db/tests/test_propose_session.py``.
"""

from datetime import UTC, datetime, timedelta

import pytest
from api.main import create_app
from api.routers.api.v1 import _caller_token_requis
from api.routers.api.v1.seance import session_db
from db import metadata
from db.models.cycle_module import CycleModule
from db.models.gym import Gym
from db.models.seance import Seance
from db.seed import seed
from fastapi.testclient import TestClient
from mistralai_capabilities.fastapi.hooks import FastAPIHooks
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, select

MAINTENANT = datetime(2026, 12, 5, 18, 0, tzinfo=UTC)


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


def test_du_jour_propose_2_a_3_options_et_le_badge_du_cycle(client: TestClient, session: Session) -> None:
    res = client.post("/api/v1/seance/du-jour", json={})

    assert res.status_code == 200
    data = res.json()
    assert data["gym_nom"] == "BlocParty"
    assert data["palier_actuel"] == "1"
    assert data["palier_propose"] == "1"  # aucune séance réalisée : le palier ne monte pas
    assert data["recuperation_restante_minutes"] == 0
    assert 2 <= len(data["options"]) <= 3
    assert all(o["palier"] == "1" for o in data["options"])
    proposees = session.exec(select(Seance).where(Seance.statut == "proposee")).all()
    assert len(proposees) == len(data["options"])


def test_du_jour_dans_une_salle_non_enregistree_cree_le_gym_a_la_volee(
    client: TestClient, session: Session
) -> None:
    res = client.post(
        "/api/v1/seance/du-jour",
        json={"gym_nom": "Annot", "etat_du_jour": {"kilter_disponible": False, "frequentation": "calme"}},
    )

    assert res.status_code == 200
    data = res.json()
    assert data["gym_nom"] == "Annot"
    assert all("Kilter" not in ex for o in data["options"] for ex in o["exercices"])
    gym = session.exec(select(Gym).where(Gym.nom == "Annot")).one()
    assert gym.etat_du_jour["kilter_disponible"] is False


def test_du_jour_apres_une_seance_sans_chute_ne_propose_jamais_au_dessus(
    client: TestClient, session: Session
) -> None:
    module = session.exec(select(CycleModule).where(CycleModule.nom == "resi")).one()
    module.palier_actuel = "2"
    gym = session.exec(select(Gym).where(Gym.nom == "BlocParty")).one()
    session.add(
        Seance(
            date=MAINTENANT - timedelta(hours=72),
            statut="realisee",
            cycle_module_id=module.id,
            gym_id=gym.id,
            palier="2",
            chutes=0,
            pompe_par_serie=[5, 5, 6, 5],
        )
    )
    session.commit()

    res = client.post("/api/v1/seance/du-jour", json={})

    data = res.json()
    assert data["palier_propose"] in {"2", "3"}
    assert int(data["palier_propose"]) <= 3


def test_choisir_garde_la_seance_choisie_et_ecarte_les_autres_proposees(
    client: TestClient, session: Session
) -> None:
    options = client.post("/api/v1/seance/du-jour", json={}).json()["options"]
    choisie = options[0]["seance_id"]

    res = client.post("/api/v1/seance/choisir", json={"seance_id": choisie})

    assert res.status_code == 200
    assert res.json()["seance_id"] == choisie
    restantes = session.exec(select(Seance).where(Seance.statut == "proposee")).all()
    assert [s.id for s in restantes] == [choisie]
