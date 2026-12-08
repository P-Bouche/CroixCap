"""La synchro du carnet de croix : import/push Oblyk (idempotent, clé voie+date) et export 8a.nu.

Hors Postgres et hors réseau : la session est une SQLite en mémoire enveloppée dans un
adaptateur async minimal, et le client Oblyk est remplacé par un ``httpx.MockTransport``.
"""

from collections.abc import Iterator

import httpx
import pytest
from api.oblyk import ClientOblyk, get_oblyk_client
from api.routers.api.v1.ticklist import get_session
from conftest import build_app
from db import metadata
from db.models.ticklist import Ticklist
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, select


class SessionAsync:
    """Enveloppe async minimale d'une ``Session`` synchrone, pour les tests hors Postgres."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, objet: object) -> None:
        self._session.add(objet)

    async def commit(self) -> None:
        self._session.commit()

    async def flush(self) -> None:
        self._session.flush()

    async def refresh(self, objet: Ticklist) -> None:
        self._session.refresh(objet)

    async def execute(self, statement):  # type: ignore[no-untyped-def]
        return self._session.execute(statement)


ASCENTS_OBLYK = [
    {"name": "La Bleue", "crag": {"name": "BlocParty"}, "date": "2026-12-07", "type": "redpoint"},
    {"name": "La Verte", "crag_name": "Annot", "date": "2026-12-06", "type": "flash"},
]


def _client_oblyk(reponse_items: list[dict], appels: list[tuple[str, str, dict]] | None = None) -> ClientOblyk:
    """Un client Oblyk adossé à un transport fictif : GET /ascent renvoie ``reponse_items``,
    et chaque POST /ascent est consigné dans ``appels``."""

    def handler(requete: httpx.Request) -> httpx.Response:
        if appels is not None and requete.method == "POST":
            import json

            appels.append((requete.method, str(requete.url), json.loads(requete.content)))
        if requete.url.path.endswith("/ascent") and requete.method == "GET":
            return httpx.Response(200, json=reponse_items)
        return httpx.Response(200, json={})

    transport = httpx.MockTransport(handler)
    return ClientOblyk(
        base_url="https://oblyk.test/api/v1",
        token="tok-test",
        client=httpx.AsyncClient(base_url="https://oblyk.test/api/v1", transport=transport),
    )


@pytest.fixture
def client() -> Iterator[TestClient]:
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


@pytest.fixture
def appels_oblyk() -> list:
    return []


def _brancher_oblyk(client: TestClient, appels: list, items: list[dict] | None = None) -> None:
    """Remplace la dépendance Oblyk par un client fictif qui consigne les POST dans ``appels``."""
    client.app.dependency_overrides[get_oblyk_client] = lambda: _client_oblyk(
        items if items is not None else ASCENTS_OBLYK, appels
    )


def test_import_oblyk_alimente_le_carnet(client: TestClient, appels_oblyk: list) -> None:
    _brancher_oblyk(client, appels_oblyk)
    res = client.post("/api/v1/sync/oblyk/import")
    assert res.status_code == 200, res.text
    assert res.json() == {"importes": 2, "ignores": 0}

    entrees = client.get("/api/v1/ticklist").json()
    assert [e["voie"] for e in entrees] == ["La Bleue", "La Verte"]
    assert entrees[0]["lieu"] == "BlocParty"
    assert entrees[0]["realisation"] == "croix"
    assert entrees[1]["realisation"] == "flash"


def test_import_oblyk_est_idempotent_sur_voie_plus_date(client: TestClient, appels_oblyk: list) -> None:
    _brancher_oblyk(client, appels_oblyk)
    client.post("/api/v1/sync/oblyk/import")
    res = client.post("/api/v1/sync/oblyk/import")
    assert res.status_code == 200, res.text
    assert res.json() == {"importes": 0, "ignores": 2}
    assert len(client.get("/api/v1/ticklist").json()) == 2


def test_saisir_une_croix_pousse_automatiquement_vers_oblyk(client: TestClient, appels_oblyk: list) -> None:
    _brancher_oblyk(client, appels_oblyk)
    res = client.post(
        "/api/v1/ticklist",
        json={
            "voie": "La Rouge",
            "lieu": "BlocParty",
            "date": "2026-12-08",
            "realisation": "flash",
            "note": "",
        },
    )
    assert res.status_code == 200, res.text
    assert len(appels_oblyk) == 1
    methode, url, body = appels_oblyk[0]
    assert methode == "POST"
    assert url.endswith("/ascent")
    assert body["name"] == "La Rouge"
    assert body["type"] == "flash"


def test_sans_token_oblyk_la_saisie_locale_fonctionne_sans_push(client: TestClient) -> None:
    # Pas de remplacement du client : le défaut lit OBLYK_API_TOKEN, vide dans les tests.
    res = client.post(
        "/api/v1/ticklist",
        json={
            "voie": "La Bleue",
            "lieu": "BlocParty",
            "date": "2026-12-07",
            "realisation": "croix",
        },
    )
    assert res.status_code == 200, res.text
    assert res.json()["voie"] == "La Bleue"


def test_export_8anu_renvoie_un_csv_importable(client: TestClient) -> None:
    client.post(
        "/api/v1/ticklist",
        json={
            "voie": "La Bleue",
            "lieu": "BlocParty",
            "date": "2026-12-07",
            "realisation": "croix",
            "note": "après 3 essais, cool",
        },
    )
    client.post(
        "/api/v1/ticklist",
        json={
            "voie": "La Verte",
            "lieu": "Annot",
            "date": "2026-12-06",
            "realisation": "flash",
        },
    )
    res = client.get("/api/v1/sync/8anu/export")
    assert res.status_code == 200, res.text
    assert res.headers["content-type"].startswith("text/csv")
    assert "attachment" in res.headers["content-disposition"]
    lignes = res.text.strip().splitlines()
    assert lignes[0] == "Date,Route,Crag,Style,Notes"
    # Antichronologique, croix -> RP, flash -> FL, la note contenant une virgule est quotée.
    assert lignes[1] == "2026-12-07,La Bleue,BlocParty,RP,\"après 3 essais, cool\""
    assert lignes[2] == "2026-12-06,La Verte,Annot,FL,"


@pytest.fixture
def client_avec_session() -> Iterator[tuple[TestClient, Session]]:
    """Comme ``client``, mais expose la session pour lire la ligne ``Sync`` tracée."""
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
        yield test_client, session
    session.close()


def test_push_oblyk_indisponible_ne_bloque_pas_la_saisie_locale(
    client_avec_session: tuple[TestClient, Session], appels_oblyk: list
) -> None:
    """Ticket #38, scénario qui casse : Oblyk en panne (500 au push) — la saisie locale est
    quand même enregistrée (200) et la synchro est tracée « erreur », pas « ok »."""
    client, session = client_avec_session

    def handler(requete: httpx.Request) -> httpx.Response:
        if requete.method == "POST":
            import json

            appels_oblyk.append((requete.method, str(requete.url), json.loads(requete.content)))
            return httpx.Response(500, json={"error": "oblyk down"})
        return httpx.Response(200, json=[])

    client.app.dependency_overrides[get_oblyk_client] = lambda: ClientOblyk(
        base_url="https://oblyk.test/api/v1",
        token="tok-test",
        client=httpx.AsyncClient(
            base_url="https://oblyk.test/api/v1", transport=httpx.MockTransport(handler)
        ),
    )

    res = client.post(
        "/api/v1/ticklist",
        json={
            "voie": "La Bleue",
            "lieu": "BlocParty",
            "date": "2026-12-07",
            "realisation": "croix",
        },
    )

    assert res.status_code == 200, res.text
    assert res.json()["voie"] == "La Bleue"
    assert len(appels_oblyk) == 1  # le push a bien été tenté
    entrees = client.get("/api/v1/ticklist").json()
    assert [e["voie"] for e in entrees] == ["La Bleue"]
    from db.models.sync import Sync

    ligne = session.exec(select(Sync).where(Sync.service == "oblyk")).one()
    assert ligne.statut == "erreur"
    assert "indisponible" in str(ligne.details)


def test_import_oblyk_sans_token_renvoie_503_explicite(client: TestClient) -> None:
    """Ticket #38, scénario qui casse : sans ``OBLYK_API_TOKEN``, l'import renvoie 503 avec le
    détail, jamais un crash ou un import vide silencieux."""
    res = client.post("/api/v1/sync/oblyk/import")

    assert res.status_code == 503
    assert "OBLYK_API_TOKEN" in res.json()["detail"]


def test_export_8anu_d_un_carnet_vide_renvoie_lentete_seule(client: TestClient) -> None:
    """Ticket #38 : un carnet vide s'exporte quand même (CSV valide, en-tête seul)."""
    res = client.get("/api/v1/sync/8anu/export")

    assert res.status_code == 200
    assert res.text.strip() == "Date,Route,Crag,Style,Notes"


def test_import_oblyk_une_seule_transaction_autour_de_la_boucle() -> None:
    """Ticket #52 : la boucle d'import ne commit pas par ligne — flush par ligne, un seul
    commit après la boucle (le second commit vient de ``enregistrer``, hors boucle)."""
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    metadata.create_all(engine)
    session = Session(engine)

    class SessionComptant(SessionAsync):
        def __init__(self, s: Session) -> None:
            super().__init__(s)
            self.commits = 0

        async def commit(self) -> None:
            self.commits += 1
            await super().commit()

    comptant = SessionComptant(session)

    async def session_sqlite() -> Iterator[SessionAsync]:
        yield comptant

    app = build_app()
    app.dependency_overrides[get_session] = session_sqlite
    app.dependency_overrides[get_oblyk_client] = lambda: _client_oblyk(ASCENTS_OBLYK)
    with TestClient(app) as client:
        res = client.post("/api/v1/sync/oblyk/import")
    assert res.status_code == 200, res.text
    assert res.json() == {"importes": 2, "ignores": 0}
    # 2 ascensions importées en UNE transaction de boucle + le commit de ``enregistrer``.
    assert comptant.commits == 2
    session.close()
