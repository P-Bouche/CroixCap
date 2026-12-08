"""L'endpoint du compte rendu rapide (ticket #4) : ``POST /api/v1/seance/cr``.

Seam testé : ``POST /api/v1/seance/cr`` — enregistre la séance réalisée (palier, chutes, pompe
par série, repos réels, durée, blocages/adaptation) puis met à jour l'état du cycle via le
workflow ``update_cycle_state`` (règles du protocole telles quelles : palier monte uniquement
sans chute, chute = redescente immédiate, pompe >= 8/10 = repos allongé, 48 h de récup min).
La session Postgres est remplacée par une session SQLite en mémoire (``dependency_overrides``) ;
les scénarios métier sont testés en détail dans ``packages/py/db/tests/test_update_cycle_state.py``.
"""

from datetime import UTC, datetime, timedelta


import pytest
from api.main import create_app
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


def _choisir_une_seance(client: TestClient) -> int:
    options = client.post("/api/v1/seance/proposer", json={}).json()["options"]
    seance_id = options[0]["seance_id"]
    client.post("/api/v1/seance/choisir", json={"seance_id": seance_id})
    return seance_id


def test_post_cr_sans_chute_fait_monter_le_palier_et_passe_la_seance_realisee(
    client: TestClient, session: Session
) -> None:
    """Ticket #4 : CR palier 1, 0 chute, pompe < 8 → palier 1 → 2, séance « realisee », le
    nouvel état du cycle est renvoyé (lisible sur le badge de la home)."""
    seance_id = _choisir_une_seance(client)

    res = client.post(
        "/api/v1/seance/cr",
        json={
            "seance_id": seance_id,
            "palier": "1",
            "chutes": 0,
            "pompe_par_serie": [5, 6, 5, 4],
            "repos_reels_minutes": 180,
            "duree_minutes": 60,
        },
    )

    assert res.status_code == 200
    data = res.json()
    assert data["seance_id"] == seance_id
    assert data["statut"] == "realisee"
    assert data["palier_avant"] == "1"
    assert data["palier_apres"] == "2"
    assert data["repos_allonge"] is False
    # 48 h de récup dues à partir de la séance réalisée.
    assert data["recuperation_restante_minutes"] in (47 * 60 + 59, 48 * 60)
    seance = session.get(Seance, seance_id)
    assert seance.statut == "realisee"
    assert seance.pompe_par_serie == [5, 6, 5, 4]
    module = session.exec(select(CycleModule).where(CycleModule.nom == "resi")).one()
    assert module.palier_actuel == "2"


def test_post_cr_avec_chute_redescend_le_palier_immediatement(
    client: TestClient, session: Session
) -> None:
    """Ticket #4 : chute en série 1-2 = redescente immédiate — palier 3 → 2."""
    module = session.exec(select(CycleModule).where(CycleModule.nom == "resi")).one()
    module.palier_actuel = "3"
    session.add(module)
    session.commit()
    seance_id = _choisir_une_seance(client)

    res = client.post(
        "/api/v1/seance/cr",
        json={"seance_id": seance_id, "palier": "3", "chutes": 1, "pompe_par_serie": [6, 7, 5, 5]},
    )

    assert res.status_code == 200
    assert res.json()["palier_apres"] == "2"
    assert session.exec(select(CycleModule).where(CycleModule.nom == "resi")).one().palier_actuel == "2"


def test_post_cr_avec_pompe_a_8_flag_repos_allonge(client: TestClient) -> None:
    """Ticket #4 : pompe >= 8/10 → flag « repos allongé » dans la réponse."""
    seance_id = _choisir_une_seance(client)

    res = client.post(
        "/api/v1/seance/cr",
        json={"seance_id": seance_id, "palier": "1", "chutes": 0, "pompe_par_serie": [6, 8, 7, 6]},
    )

    assert res.status_code == 200
    assert res.json()["repos_allonge"] is True


def test_post_cr_moins_de_48_h_apres_une_seance_realisee_renvoie_400(
    client: TestClient, session: Session
) -> None:
    """Ticket #4 : 48 h de récup min — un CR 12 h après la dernière séance réalisée = 400
    explicite, la séance n'est pas modifiée."""
    module = session.exec(select(CycleModule).where(CycleModule.nom == "resi")).one()
    gym = session.exec(select(Gym).where(Gym.nom == "BlocParty")).one()
    session.add(
        Seance(
            # La séance du jour créée par /proposer est datée à l'instant réel : la précédente
            # est calée 12 h avant cet instant.
            date=datetime.now(UTC) - timedelta(hours=12),
            statut="realisee",
            cycle_module_id=module.id,
            gym_id=gym.id,
            palier="1",
            chutes=0,
            pompe_par_serie=[5, 5, 5, 5],
        )
    )
    session.commit()
    seance_id = _choisir_une_seance(client)

    res = client.post(
        "/api/v1/seance/cr",
        json={"seance_id": seance_id, "palier": "1", "chutes": 0, "pompe_par_serie": [5, 5, 5, 5]},
    )

    assert res.status_code == 400
    assert "48 h" in res.json()["detail"]
    assert session.get(Seance, seance_id).statut == "choisie"


def test_post_cr_sur_seance_inconnue_renvoie_400_pas_un_500(client: TestClient) -> None:
    """Ticket #4, scénario qui casse : ``seance_id`` inexistant → 400, jamais un 500."""
    res = client.post(
        "/api/v1/seance/cr",
        json={"seance_id": 9999, "palier": "1", "chutes": 0, "pompe_par_serie": [5, 5, 5, 5]},
    )

    assert res.status_code == 400
    assert "9999" in res.json()["detail"]


def test_post_cr_avec_pompe_hors_0_10_renvoie_400(client: TestClient, session: Session) -> None:
    """Ticket #4, scénario qui casse : pompe à 11/10 (hors protocole 0-10) → 400."""
    seance_id = _choisir_une_seance(client)

    res = client.post(
        "/api/v1/seance/cr",
        json={"seance_id": seance_id, "palier": "1", "chutes": 0, "pompe_par_serie": [5, 11, 5, 5]},
    )

    assert res.status_code == 400
    assert "0-10" in res.json()["detail"]
    assert session.get(Seance, seance_id).statut == "choisie"


def test_post_cr_enregistre_blocages_et_adaptation(client: TestClient, session: Session) -> None:
    """Ticket #4 : le CR porte les blocages déclarés et l'adaptation choisie."""
    seance_id = _choisir_une_seance(client)

    res = client.post(
        "/api/v1/seance/cr",
        json={
            "seance_id": seance_id,
            "palier": "1",
            "chutes": 0,
            "pompe_par_serie": [5, 5, 5, 5],
            "blocages": ["kilter_indisponible"],
            "adaptation_choisie": "Séance sans Kilter",
        },
    )

    assert res.status_code == 200
    seance = session.get(Seance, seance_id)
    assert seance.blocages == ["kilter_indisponible"]
    assert seance.adaptation_choisie == "Séance sans Kilter"
