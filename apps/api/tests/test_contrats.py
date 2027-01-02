"""Frontière web↔API des contrats de famille (Lot 1a, ticket #92), testée en HTTP.

Seams testés :
- ``POST /api/v1/contrats/mesures/valider`` et ``POST /api/v1/contrats/actions/valider`` — les
  DTO Pydantic (union discriminée) rejettent les payloads invalides avec une erreur claire (422
  qui pointe le champ), et renvoient le payload normalisé quand il est valide ;
- ``POST/GET /api/v1/protocole`` — ``Protocole.valeurs`` n'est lu/écrit qu'au travers du schéma
  validé (AC4) : clé inconnue → 422, valeur sans provenance → 400 avec message clair, version en
  base hors contrat → erreur explicite à la lecture ;
- ``construire_snapshot`` (chat) — ``regles_progression`` est lu via le schéma validé (AC4).

Critères du ticket #92 : AC1 (contrat typé par famille), AC2 (rejet clair), AC3 (effort 5
niveaux, pompe 0-10 seulement quand la grille la demande), AC4 (champs JSON derrière schémas).
"""

from datetime import UTC, datetime

import pytest
from api.chat import construire_snapshot
from api.main import create_app
from api.routers.api.v1.seance import session_db
from db import metadata
from db.contrats.regles import valider_regles_progression
from db.models.protocole import Protocole
from db.seed import seed
from fastapi.testclient import TestClient
from mistralai_capabilities.fastapi.hooks import FastAPIHooks
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlmodel import Session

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


def _locs(res) -> str:
    """Les chemins de champs refusés par un 422, en une chaîne (assertions de clarté)."""
    return " | ".join(str(e.get("loc")) for e in res.json()["detail"])


# ------------------------------------------------------------------ mesures à la frontière (AC1-3)


def test_mesures_resi_valides_sont_acceptees_et_renvoyes_normalisees(client: TestClient) -> None:
    """AC1 : le DTO de l'union discriminée accepte les mesures de la grille resi."""
    res = client.post(
        "/api/v1/contrats/mesures/valider",
        json={
            "famille": "resi",
            "chutes_par_serie": [0, 1, 0, 0],
            "pompe_par_serie": [3, 5, 8, 6],
            "repos_reels_minutes": 3,
            "effort_par_serie": ["modere", "dur", "dur", "tres_dur"],
        },
    )
    assert res.status_code == 200, res.text
    assert res.json()["famille"] == "resi"
    assert res.json()["pompe_par_serie"] == [3, 5, 8, 6]


def test_mesures_d_une_autre_famille_sont_acceptees(client: TestClient) -> None:
    """AC1 : chacune des 4 familles passe par sa branche de l'union."""
    for payload in [
        {
            "famille": "force_max",
            "charge_ajoutee_kg": 5.0,
            "duree_suspension_secondes": [7, 5],
            "effort_par_serie": ["dur", "tres_dur"],
        },
        {
            "famille": "puissance",
            "repetitions": [{"reussite": True, "qualite_contact": "net"}],
            "effort": "dur",
        },
        {
            "famille": "aerobie",
            "duree_grimpe_continue_minutes": 25,
            "pompe_relevee": [2, 3, 4],
            "recuperations_minutes": [2],
        },
    ]:
        res = client.post("/api/v1/contrats/mesures/valider", json=payload)
        assert res.status_code == 200, f"{payload['famille']}: {res.text}"
        assert res.json()["famille"] == payload["famille"]


def test_une_pompe_hors_0_10_est_refusee_avec_le_champ_en_erreur(client: TestClient) -> None:
    """AC2/AC3 : pompe 11 → 422 qui pointe pompe_par_serie, message explicite."""
    res = client.post(
        "/api/v1/contrats/mesures/valider",
        json={
            "famille": "resi",
            "chutes_par_serie": [0],
            "pompe_par_serie": [11],
            "effort_par_serie": ["dur"],
        },
    )
    assert res.status_code == 422
    assert "pompe_par_serie" in _locs(res)


def test_la_pompe_fournie_a_une_famille_qui_ne_la_demande_pas_est_refusee(
    client: TestClient,
) -> None:
    """AC3 : force max ne demande pas la pompe — la fournir est refusé (422), pas ignoré."""
    res = client.post(
        "/api/v1/contrats/mesures/valider",
        json={
            "famille": "force_max",
            "charge_ajoutee_kg": 5.0,
            "duree_suspension_secondes": [7],
            "effort_par_serie": ["dur"],
            "pompe_par_serie": [5],
        },
    )
    assert res.status_code == 422
    assert "pompe_par_serie" in _locs(res)


def test_un_effort_hors_des_5_niveaux_est_refuse(client: TestClient) -> None:
    """AC3 : pas de RPE chiffré — l'effort est un des 5 niveaux, un entier est refusé."""
    res = client.post(
        "/api/v1/contrats/mesures/valider",
        json={
            "famille": "resi",
            "chutes_par_serie": [0],
            "pompe_par_serie": [5],
            "effort_par_serie": [7],
        },
    )
    assert res.status_code == 422
    assert "effort_par_serie" in _locs(res)


def test_une_famille_inconnue_est_refusee_avec_les_tags_attendus(client: TestClient) -> None:
    """AC2 : « technique » n'est pas une famille du contrat ; l'erreur liste les tags attendus."""
    res = client.post("/api/v1/contrats/mesures/valider", json={"famille": "technique"})
    assert res.status_code == 422
    detail = str(res.json()["detail"])
    assert "technique" in detail
    assert "resi" in detail


# ------------------------------------------------------------------ actions à la frontière (AC1-3)


def test_action_repos_allonge_valide_des_8_et_refusee_en_dessous(client: TestClient) -> None:
    """AC3 : pompe >= 8/10 = repos allongé ; 7/10 ne déclenche pas l'action."""
    ok = client.post(
        "/api/v1/contrats/actions/valider",
        json={"famille": "resi", "type": "repos_allonge", "pompe": 8},
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["variable"] == "repos"

    refuse = client.post(
        "/api/v1/contrats/actions/valider",
        json={"famille": "resi", "type": "repos_allonge", "pompe": 7},
    )
    assert refuse.status_code == 422
    assert "pompe" in _locs(refuse)


def test_action_redescente_palier_hors_series_1_2_est_refusee(client: TestClient) -> None:
    """AC2 : la redescente immédiate ne vise que les séries 1-2."""
    res = client.post(
        "/api/v1/contrats/actions/valider",
        json={"famille": "resi", "type": "redescente_palier", "serie_chute": 3},
    )
    assert res.status_code == 422
    assert "serie_chute" in _locs(res)


def test_action_niveau_en_dessous_exige_un_depassement_de_cible(client: TestClient) -> None:
    """AC2 : aérobie — pas de descente de niveau si la pompe ne dépasse pas la cible."""
    ok = client.post(
        "/api/v1/contrats/actions/valider",
        json={"famille": "aerobie", "type": "niveau_en_dessous", "pompe_relevee": 5},
    )
    assert ok.status_code == 200, ok.text

    refuse = client.post(
        "/api/v1/contrats/actions/valider",
        json={"famille": "aerobie", "type": "niveau_en_dessous", "pompe_relevee": 4},
    )
    assert refuse.status_code == 422
    assert "cible" in str(refuse.json()["detail"])


def test_un_type_d_action_inconnu_est_refuse(client: TestClient) -> None:
    res = client.post(
        "/api/v1/contrats/actions/valider", json={"famille": "resi", "type": "action_inconnue"}
    )
    assert res.status_code == 422


# ------------------------------------------------------- Protocole.valeurs à la frontière (AC4)


def test_protocole_refuse_une_cle_hors_contrat_dans_les_valeurs(client: TestClient) -> None:
    """AC4 : une clé inconnue n'est plus du JSON libre accepté — 422 qui pointe la clé."""
    res = client.post(
        "/api/v1/protocole",
        json={"valeurs": {"rpe_cible": 7}, "provenance": {"rpe_cible": "test"}},
    )
    assert res.status_code == 422
    assert "rpe_cible" in _locs(res)


def test_protocole_refuse_une_valeur_sans_provenance_avec_message_clair(
    client: TestClient,
) -> None:
    """AC4 : chaque valeur porte sa provenance (PRODUCT.md Temps 3) — 400 explicite."""
    res = client.post("/api/v1/protocole", json={"valeurs": {"palier_depart": "1"}})
    assert res.status_code == 400
    assert "Provenance manquante" in res.json()["detail"]
    assert "palier_depart" in res.json()["detail"]


def test_protocole_ecrit_puis_relit_des_valeurs_validees(client: TestClient) -> None:
    """AC4 : l'écriture normalise par le schéma, la lecture repasse par le schéma."""
    res = client.post(
        "/api/v1/protocole",
        json={
            "valeurs": {"palier_depart": "1", "dominante": "resi"},
            "provenance": {"palier_depart": "test", "dominante": "personnel"},
        },
    )
    assert res.status_code == 200, res.text
    assert res.json()["version"] == 1
    assert res.json()["valeurs"] == {"palier_depart": "1", "dominante": "resi"}

    lu = client.get("/api/v1/protocole")
    assert lu.status_code == 200
    assert lu.json()["valeurs"] == {"palier_depart": "1", "dominante": "resi"}
    assert lu.json()["provenance"]["dominante"] == "personnel"


def test_protocole_en_base_hors_contrat_est_signale_a_la_lecture(
    client: TestClient, session: Session
) -> None:
    """AC4 : une version legacy hors contrat n'est pas réinterprétée — erreur explicite."""
    session.add(Protocole(version=1, valeurs={"rpe_cible": 7}, provenance={}))
    session.commit()

    res = client.get("/api/v1/protocole")
    assert res.status_code == 500
    assert "contrat" in res.json()["detail"].lower()


# ------------------------------------------------------- snapshot du chat : lecture validée (AC4)


def test_le_snapshot_du_chat_lit_les_regles_via_le_schema(session: Session) -> None:
    """AC4 : le snapshot envoyé au LLM porte des regles_progression validées par le contrat."""
    snapshot = construire_snapshot(session, maintenant=MAINTENANT)
    regles = snapshot["module_actif"]["regles_progression"]
    assert regles["famille"] == "resi"
    # La forme lue repasse le contrat (round-trip lecture → validation).
    validees = valider_regles_progression(regles)
    assert validees.protocole == "4x4"
    assert validees.calibrage == "bleus, jamais les rouges"
