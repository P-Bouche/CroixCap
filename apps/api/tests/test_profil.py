"""Les endpoints du profil (ticket #36) : ``GET /api/v1/profil`` (profil + cycle + plan macro) et
``POST /api/v1/profil`` (édition du Profile existant, mono-utilisateur v1 — ADR 0003).

Seam testé : les routes HTTP, avec la session Postgres remplacée par une session SQLite en
mémoire seedée (``dependency_overrides``), comme ``test_seance.py``.
"""

import pytest
from api.main import create_app
from api.routers.api.v1.seance import session_db
from db import metadata
from db.models.profile import Profile
from db.seed import RADAR_PAUL, seed
from fastapi.testclient import TestClient
from mistralai_capabilities.fastapi.hooks import FastAPIHooks
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, select

MAJ_VALIDE = {
    "objectif_principal": "Passer 7a+ en falaise",
    "objectifs_secondaires": ["Consigner chaque séance (CR < 30 s)"],
    "n_max": "7a+",
    "n_a_vue": "7a",
    "radar": RADAR_PAUL,
    "plus": "Régularité des séances",
    "moins": "Peur en tête en falaise",
}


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
    return TestClient(app)


def test_get_profil_donne_le_profile_le_cycle_et_le_plan_macro(client: TestClient) -> None:
    res = client.get("/api/v1/profil")

    assert res.status_code == 200
    data = res.json()
    profil = data["profil"]
    assert "Paul" in profil["nom"]
    assert profil["n_max"] == "7a"
    assert profil["n_a_vue"] == "6c+"
    assert profil["radar"] == RADAR_PAUL
    assert "attentes_lundis" not in profil  # ADR 0003 : champ supprimé
    cycle = data["cycle"]
    assert cycle["module_actif"] == "resi"
    assert cycle["palier_actuel"] == "1"
    assert cycle["palier_propose"] == "1"  # aucune séance réalisée : le palier ne monte pas
    assert cycle["recuperation_restante_minutes"] == 0
    assert cycle["repos_allonge"] is False
    plan = data["plan_macro"]
    assert plan["nom"].startswith("Cycle resi")
    assert plan["date_debut"] == "2026-11-02"
    jalons = " ".join(str(j) for j in plan["jalons"]).lower()
    assert "lundi" in jalons and "coach" in jalons  # les revues du lundi coach = jalons PlanMacro
    assert plan["objectifs"]


def test_post_profil_met_a_jour_le_profile_existant_en_place(client: TestClient, session: Session) -> None:
    res = client.post("/api/v1/profil", json=MAJ_VALIDE)

    assert res.status_code == 200
    data = res.json()
    assert data["profil"]["n_max"] == "7a+"
    assert data["profil"]["objectif_principal"] == "Passer 7a+ en falaise"
    assert len(session.exec(select(Profile)).all()) == 1  # jamais de création (ADR 0003)
    profil = session.exec(select(Profile)).one()
    assert profil.n_a_vue == "7a"


def test_post_profil_refuse_un_radar_mal_forme(client: TestClient, session: Session) -> None:
    radar_invalide = {domaine: {**axes, "endurance": 9} for domaine, axes in RADAR_PAUL.items()}
    res = client.post("/api/v1/profil", json={**MAJ_VALIDE, "radar": radar_invalide})

    assert res.status_code == 400
    assert session.exec(select(Profile)).one().n_max == "7a"  # rien n'a changé


def test_post_profil_sans_profile_seed_renvoie_400(session: Session) -> None:
    from env.telemetry import env as telemetry_env

    telemetry_env.telemetry_enabled = False
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    metadata.create_all(engine)
    with Session(engine) as session_vide:
        app = create_app(hooks=FastAPIHooks.empty())
        app.dependency_overrides[session_db] = lambda: session_vide
        client_vide = TestClient(app)
        res = client_vide.post("/api/v1/profil", json=MAJ_VALIDE)
        assert res.status_code == 400
        assert "seed" in res.json()["detail"]


def test_post_cycle_fin_de_cycle_bloque_sans_radar_re_note(
    client: TestClient, session: Session
) -> None:
    """Ticket #6 : fin de cycle atteinte (plan ramené à hier) mais radar non re-neté → 400, rien n'écrit."""
    from datetime import date

    from db.models.plan_macro import PlanMacro

    plan = session.exec(select(PlanMacro)).one()
    plan.date_fin = date(2026, 12, 4)  # fin de cycle atteinte « aujourd'hui » (2026-12-05)
    session.add(plan)
    session.commit()

    res = client.post("/api/v1/cycle/fin-de-cycle", json={"radar": None})

    assert res.status_code == 400
    assert "radar" in res.json()["detail"].lower()
    assert session.exec(select(Profile)).one().radar == RADAR_PAUL


def test_post_cycle_fin_de_cycle_recommande_le_module_suivant_et_met_a_jour_le_plan(
    client: TestClient, session: Session
) -> None:
    """Ticket #6 : radar re-neté avec le domaine Mental dégradé → module « mental », nouveau plan macro."""
    from datetime import date

    from db.models.cycle_module import CycleModule
    from db.models.plan_macro import PlanMacro

    plan = session.exec(select(PlanMacro)).one()
    plan.date_fin = date(2026, 12, 4)
    session.add(plan)
    session.commit()
    nouveau_radar = {d: dict(axes) for d, axes in RADAR_PAUL.items()}
    nouveau_radar["Mental"] = {axe: 1 for axe in nouveau_radar["Mental"]}

    res = client.post("/api/v1/cycle/fin-de-cycle", json={"radar": nouveau_radar})

    assert res.status_code == 200
    data = res.json()
    assert data["cycle_termine"] is True
    assert data["module_suivant"] == "mental"
    assert session.exec(select(Profile)).one().radar == nouveau_radar
    module = session.exec(select(CycleModule).where(CycleModule.nom == "mental")).one()
    assert module.palier_actuel == "1"
