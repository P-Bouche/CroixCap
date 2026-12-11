"""Les endpoints « séance du jour » (lecture GET / écriture POST), testés avec une base SQLite seedée.

Seam testé : ``GET /api/v1/seance/du-jour`` (lecture seule), ``POST /api/v1/seance/proposer``
(régénère les options + ménage des proposées non choisies), ``POST /api/v1/seance/choisir``
(statuts « choisie »/« ecartee »), ``POST /api/v1/seance/adapter`` (400 si blocage non reconnu).
La session Postgres est remplacée par une session SQLite en mémoire (``dependency_overrides``) ;
le workflow derrière est testé en détail dans ``packages/py/db/tests/test_propose_session.py``.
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
    return TestClient(app)


def test_get_du_jour_ne_cree_rien_et_repli_sur_la_salle_seed(client: TestClient, session: Session) -> None:
    res = client.get("/api/v1/seance/du-jour")

    assert res.status_code == 200
    data = res.json()
    assert data["gym_nom"] == "BlocParty"
    assert data["palier_actuel"] == "1"
    assert data["recuperation_restante_minutes"] == 0
    assert data["options"] == []
    assert session.exec(select(Seance)).all() == []


def test_post_proposer_genere_2_a_3_options_et_le_badge_du_cycle(client: TestClient, session: Session) -> None:
    res = client.post("/api/v1/seance/proposer", json={})

    assert res.status_code == 200
    data = res.json()
    assert data["gym_nom"] == "BlocParty"
    assert data["palier_propose"] == "1"  # aucune séance réalisée : le palier ne monte pas
    assert 2 <= len(data["options"]) <= 3
    assert all(o["statut"] == "proposee" for o in data["options"])
    proposees = session.exec(select(Seance).where(Seance.statut == "proposee")).all()
    assert len(proposees) == len(data["options"])


def test_post_proposer_dans_une_salle_non_enregistree_puis_get_garde_cette_salle(
    client: TestClient, session: Session
) -> None:
    res = client.post(
        "/api/v1/seance/proposer",
        json={"gym_nom": "Annot", "etat_du_jour": {"kilter_disponible": False, "frequentation": "calme"}},
    )

    assert res.status_code == 200
    assert res.json()["gym_nom"] == "Annot"
    gym = session.exec(select(Gym).where(Gym.nom == "Annot")).one()
    assert gym.etat_du_jour["kilter_disponible"] is False
    # Refetch en lecture : la salle du jour ne revient pas à BlocParty.
    relu = client.get("/api/v1/seance/du-jour").json()
    assert relu["gym_nom"] == "Annot"
    assert len(relu["options"]) == res.json()["options"].__len__()


def test_get_du_jour_apres_proposition_lit_les_options_sans_en_creer_de_nouvelles(
    client: TestClient, session: Session
) -> None:
    client.post("/api/v1/seance/proposer", json={})
    avant = len(session.exec(select(Seance)).all())

    res = client.get("/api/v1/seance/du-jour")

    data = res.json()
    assert 2 <= len(data["options"]) <= 3
    assert len(session.exec(select(Seance)).all()) == avant


def test_post_proposer_fait_le_menage_des_proposees_non_choisies_du_jour(
    client: TestClient, session: Session
) -> None:
    premiere = client.post("/api/v1/seance/proposer", json={}).json()["options"]

    seconde = client.post("/api/v1/seance/proposer", json={}).json()["options"]

    ecartees = session.exec(select(Seance).where(Seance.statut == "ecartee")).all()
    assert {s.id for s in ecartees} == {o["seance_id"] for o in premiere}
    proposees = session.exec(select(Seance).where(Seance.statut == "proposee")).all()
    assert {s.id for s in proposees} == {o["seance_id"] for o in seconde}


def test_choisir_puis_refetch_le_choix_persiste(client: TestClient, session: Session) -> None:
    options = client.post("/api/v1/seance/proposer", json={}).json()["options"]
    choisie = options[0]["seance_id"]

    res = client.post("/api/v1/seance/choisir", json={"seance_id": choisie})

    assert res.status_code == 200
    assert res.json()["seance_id"] == choisie
    assert session.get(Seance, choisie).statut == "choisie"
    assert len(session.exec(select(Seance).where(Seance.statut == "ecartee")).all()) == len(options) - 1
    # Refetch en lecture : le badge « choisie » survit, rien n'est supprimé.
    relu = client.get("/api/v1/seance/du-jour").json()
    assert [(o["seance_id"], o["statut"]) for o in relu["options"]] == [(choisie, "choisie")]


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

    data = client.post("/api/v1/seance/proposer", json={}).json()

    assert data["palier_propose"] in {"2", "3"}
    assert int(data["palier_propose"]) <= 3


def test_adapter_avec_texte_libre_non_reconnu_renvoie_400_avec_le_message(
    client: TestClient, session: Session
) -> None:
    options = client.post("/api/v1/seance/proposer", json={}).json()["options"]

    res = client.post(
        "/api/v1/seance/adapter",
        json={"seance_id": options[0]["seance_id"], "texte_libre": "ariencompris"},
    )

    assert res.status_code == 400
    assert "non reconnu" in res.json()["detail"]


def test_choisir_une_seance_inconnue_renvoie_400_pas_un_500(
    client: TestClient, session: Session
) -> None:
    """Ticket #34, scénario qui casse : choisir un ``seance_id`` qui n'existe pas (ou déjà
    choisie/écartée) doit être un 400 explicite, jamais un 500 silencieux."""
    client.post("/api/v1/seance/proposer", json={})
    res = client.post("/api/v1/seance/choisir", json={"seance_id": 9999})

    assert res.status_code == 400
    assert "9999" in res.json()["detail"]
    assert session.exec(select(Seance).where(Seance.statut == "choisie")).all() == []


def test_choisir_deux_fois_la_meme_seance_renvoie_400_la_seconde_fois(
    client: TestClient, session: Session
) -> None:
    """Ticket #34, scénario qui casse : une séance déjà « choisie » n'est plus « proposee »,
    le second choix doit échouer explicitement (400), pas repasser silencieusement."""
    options = client.post("/api/v1/seance/proposer", json={}).json()["options"]
    choisie = options[0]["seance_id"]
    assert client.post("/api/v1/seance/choisir", json={"seance_id": choisie}).status_code == 200

    res = client.post("/api/v1/seance/choisir", json={"seance_id": choisie})

    assert res.status_code == 400
    assert session.get(Seance, choisie).statut == "choisie"


def test_adapter_avec_seance_inconnue_renvoie_400_pas_un_500(client: TestClient) -> None:
    """Ticket #34, scénario qui casse : déclarer un blocage sur une séance inexistante = 400."""
    res = client.post(
        "/api/v1/seance/adapter", json={"seance_id": 9999, "blocage": "foule"}
    )

    assert res.status_code == 400
    assert "9999" in res.json()["detail"]


def test_proposer_dans_une_autre_salle_ecarte_les_zombie_de_la_salle_du_jour(
    client: TestClient, session: Session
) -> None:
    """Ticket #52 : le ménage auto des proposées non choisies est scoping « même jour » tout court —
    proposer à Annot écarte aussi les « zombie » restées proposées à BlocParty le même jour."""
    blocparty = client.post("/api/v1/seance/proposer", json={}).json()["options"]
    ids_blocparty = {o["seance_id"] for o in blocparty}

    res = client.post(
        "/api/v1/seance/proposer",
        json={"gym_nom": "Annot", "etat_du_jour": {"kilter_disponible": False}},
    )

    assert res.status_code == 200
    ecartees = {s.id for s in session.exec(select(Seance).where(Seance.statut == "ecartee")).all()}
    assert ids_blocparty <= ecartees  # les zombie de BlocParty sont écartées
    encore_proposees = {
        s.id for s in session.exec(select(Seance).where(Seance.statut == "proposee")).all()
    }
    assert not (ids_blocparty & encore_proposees)
    assert any(
        s.gym_id != session.exec(select(Gym).where(Gym.nom == "BlocParty")).one().id
        for s in session.exec(select(Seance).where(Seance.statut == "proposee")).all()
    )  # les nouvelles sont bien à Annot


def test_post_proposer_salle_inconnue_sans_etat_renvoie_des_questions_sans_creer(
    client: TestClient, session: Session
) -> None:
    """Vague 2 (#76, docs/PRODUCT.md, intention salle) : salle inconnue sans état du jour → 200
    avec 2-3 ``questions_salle``, aucune salle créée, aucune option écrite."""
    res = client.post("/api/v1/seance/proposer", json={"gym_nom": "Salle Inconnue"})

    assert res.status_code == 200
    data = res.json()
    assert data["gym_nom"] == "Salle Inconnue"
    assert len(data["questions_salle"]) == 3
    assert data["options"] == []
    assert session.exec(select(Gym).where(Gym.nom == "Salle Inconnue")).first() is None


def test_post_proposer_salle_inconnue_avec_etat_cree_le_profil_persistant(
    client: TestClient, session: Session
) -> None:
    """Vague 2 (#76) : avec l'état du jour (réponses aux questions), la salle est créée avec son
    profil persisté pour la prochaine fois."""
    etat = {"frequentation": "calme", "kilter_disponible": True}
    res = client.post(
        "/api/v1/seance/proposer", json={"gym_nom": "Nouvelle Salle", "etat_du_jour": etat}
    )

    assert res.status_code == 200
    assert res.json()["questions_salle"] == []
    assert len(res.json()["options"]) > 0
    gym = session.exec(select(Gym).where(Gym.nom == "Nouvelle Salle")).one()
    assert gym.etat_du_jour == etat


def test_post_seance_realisee_ecrit_une_seance_realisee(client: TestClient, session: Session) -> None:
    """Vague 3 (#78, intention 3) : POST /realisee écrit une Seance « realisee » (salle créée)."""
    res = client.post(
        "/api/v1/seance/realisee",
        json={
            "date": "2026-12-09",
            "gym_nom": "Bréa",
            "palier": "3",
            "chutes": 1,
            "pompe_par_serie": [6, 7],
            "duree_minutes": 50,
            "note": "gainage + volume",
        },
    )

    assert res.status_code == 200
    data = res.json()
    assert data["statut"] == "realisee"
    assert data["gym_nom"] == "Bréa"
    seance = session.get(Seance, data["seance_id"])
    assert seance.statut == "realisee"
    assert seance.chutes == 1
    assert seance.note == "gainage + volume"


def test_post_seance_realisee_date_invalide_renvoie_400(client: TestClient) -> None:
    """Vague 3 (#78) : champs invalides → 400 explicite, pas un 500."""
    res = client.post(
        "/api/v1/seance/realisee",
        json={"date": "pas-une-date", "gym_nom": "Bréa"},
    )
    assert res.status_code == 400


def test_protocole_get_404_puis_post_cree_des_versions_successives(client: TestClient, session: Session) -> None:
    """Vague 4 (#80) : GET /protocole → 404 tant qu'aucune version ; POST incrémente la version."""
    from db.models.protocole import Protocole

    assert client.get("/api/v1/protocole").status_code == 404

    r1 = client.post(
        "/api/v1/protocole",
        json={"valeurs": {"palier_depart": "1"}, "provenance": {"palier_depart": "test"}},
    )
    assert r1.status_code == 200
    assert r1.json()["version"] == 1

    r2 = client.post(
        "/api/v1/protocole",
        json={"valeurs": {"palier_depart": "2"}, "provenance": {"palier_depart": "personnel"}},
    )
    assert r2.json()["version"] == 2

    lu = client.get("/api/v1/protocole").json()
    assert lu["version"] == 2
    assert lu["provenance"]["palier_depart"] == "personnel"
    assert len(session.exec(select(Protocole)).all()) == 2
