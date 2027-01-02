"""Le chatbot ancré sur l'état de l'app (ticket #39, ADR 0002), testé avec une base SQLite seedée.

Seams testés : ``construire_snapshot`` (contenu borné : module actif, salle du jour + état, dernières
séances + CR, blocages ouverts, ExerciseDB par domaine), ``SYSTEM_PROMPT`` (règles du protocole),
et ``POST /api/v1/chat/message`` avec le LLM simulé — le chat ne décide ni n'écrit jamais : la réponse
peut contenir une action en attente (transitoire, jamais persistée avant confirmation par tap).
"""

import json
from datetime import UTC, datetime, timedelta

import pytest
from api.chat import SYSTEM_PROMPT, construire_snapshot, repondre_chat
from api.main import create_app
from api.routers.api.v1.chat import session_db as chat_session_db
from api.routers.api.v1.seance import session_db
from db import metadata
from db.models.seance import Seance
from db.seed import seed
from db.workflows.propose_session import propose_session
from fastapi.testclient import TestClient
from mistralai_capabilities.fastapi.hooks import FastAPIHooks
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, select

MAINTENANT = datetime(2026, 12, 5, 18, 0, tzinfo=UTC)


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
    app.dependency_overrides[chat_session_db] = lambda: session
    return TestClient(app)


def test_le_snapshot_contient_module_actif_salle_du_jour_et_exercices_par_domaine(
    session: Session,
) -> None:
    snapshot = construire_snapshot(session, maintenant=MAINTENANT)

    assert snapshot["module_actif"]["nom"] == "resi"
    assert snapshot["module_actif"]["palier_actuel"] == "1"
    assert snapshot["salle_du_jour"]["nom"] == "BlocParty"
    assert snapshot["salle_du_jour"]["etat_du_jour"]["kilter_disponible"] is True
    assert snapshot["dernieres_seances"] == []
    assert snapshot["blocages_ouverts"] == []
    exercices = snapshot["exercise_db"]
    assert exercices, "ExerciseDB seedée non vide"
    assert all("domaine_radar" in ex and "nom" in ex for ex in exercices)
    # Taille bornée : le LLM ne voit que ce qu'on lui envoie.
    assert len(exercices) <= 20
    assert len(snapshot["dernieres_seances"]) <= 5


def test_le_snapshot_liste_les_dernieres_seances_realisees_avec_leur_cr(session: Session) -> None:
    from db.models.cycle_module import CycleModule

    module = session.exec(select(CycleModule)).one()
    session.add(
        Seance(
            date=datetime(2026, 12, 3, 18, 0, tzinfo=UTC),
            statut="realisee",
            cycle_module_id=module.id,
            gym_id=1,
            palier="1",
            chutes=2,
            pompe_par_serie=[6, 7, 8],
            blocages=["foule"],
            adaptation_choisie="Volume continu",
        )
    )
    session.commit()

    snapshot = construire_snapshot(session, maintenant=MAINTENANT)

    assert len(snapshot["dernieres_seances"]) == 1
    derniere = snapshot["dernieres_seances"][0]
    assert derniere["chutes"] == 2
    assert derniere["pompe_par_serie"] == [6, 7, 8]
    assert derniere["blocages"] == ["foule"]


def test_snapshot_blocages_ouverts_sont_bornes_au_jour_heure_de_paris(session: Session) -> None:
    """Ticket #50 : le filtre « blocages ouverts » est borné au jour Europe/Paris — une séance à
    00h30 heure de Paris le 5 déc. (veille en UTC, 2026-12-04 23:30 UTC) en fait partie à 09h00
    heure de Paris ; celle de la veille (21h00 heure de Paris le 4 déc.) non."""
    from db.models.cycle_module import CycleModule

    module = session.exec(select(CycleModule)).one()
    veille_paris = Seance(
        date=datetime(2026, 12, 4, 20, 0, tzinfo=UTC),  # 21:00 heure de Paris, 4 déc.
        statut="proposee",
        cycle_module_id=module.id,
        gym_id=1,
        blocages=["foule"],
    )
    minuit_trente_paris = Seance(
        date=datetime(2026, 12, 4, 23, 30, tzinfo=UTC),  # 00:30 heure de Paris, 5 déc.
        statut="proposee",
        cycle_module_id=module.id,
        gym_id=1,
        blocages=["kilter_indisponible"],
    )
    session.add_all([veille_paris, minuit_trente_paris])
    session.commit()

    snapshot = construire_snapshot(session, maintenant=datetime(2026, 12, 5, 8, 0, tzinfo=UTC))

    assert [b["seance_id"] for b in snapshot["blocages_ouverts"]] == [minuit_trente_paris.id]
    assert snapshot["blocages_ouverts"][0]["blocages"] == ["kilter_indisponible"]


def test_le_system_prompt_porte_les_regles_du_protocole_telles_quelles() -> None:
    assert "48 h" in SYSTEM_PROMPT
    assert "8/10" in SYSTEM_PROMPT
    assert "bleus" in SYSTEM_PROMPT and "rouges" in SYSTEM_PROMPT
    assert "une seule variable" in SYSTEM_PROMPT
    # Le LLM formule, le workflow décide : aucune écriture directe depuis le chat.
    assert "JSON" in SYSTEM_PROMPT


def test_repondre_chat_renvoie_la_reponse_et_l_action_en_attente_sans_rien_ecrire(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "api.chat._appel_llm",
        lambda messages: json.dumps(
            {
                "reponse": "Tu es au palier 1, aucune séance réalisée : on reste au palier 1.",
                "action": {"type": "proposer"},
            },
            ensure_ascii=False,
        ),
    )
    avant = len(session.exec(select(Seance)).all())

    resultat = repondre_chat(session, "Où j'en suis dans mon cycle ?", maintenant=MAINTENANT)

    assert "palier 1" in resultat.reponse
    assert resultat.action is not None and resultat.action.type == "proposer"
    # Aucune écriture : l'action reste en attente de confirmation par tap.
    assert len(session.exec(select(Seance)).all()) == avant


def test_repondre_chat_repli_sur_le_texte_brut_si_le_llm_ne_repond_pas_en_json(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "api.chat._appel_llm", lambda messages: "Réponse libre du LLM, pas de JSON."
    )

    resultat = repondre_chat(session, "hello", maintenant=MAINTENANT)

    assert resultat.reponse == "Réponse libre du LLM, pas de JSON."
    assert resultat.action is None


def test_repondre_chat_ignore_une_action_de_type_inconnu(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "api.chat._appel_llm",
        lambda messages: json.dumps({"reponse": "ok", "action": {"type": "supprimer_tout"}}),
    )

    resultat = repondre_chat(session, "hello", maintenant=MAINTENANT)

    assert resultat.reponse == "ok"
    assert resultat.action is None


def test_post_chat_message_avec_le_llm_simule(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "api.chat._appel_llm",
        lambda messages: json.dumps(
            {"reponse": "Séance du jour proposée chez BlocParty.", "action": None},
            ensure_ascii=False,
        ),
    )

    res = client.post("/api/v1/chat/message", json={"message": "Quoi de prévu aujourd'hui ?"})

    assert res.status_code == 200
    data = res.json()
    assert data["reponse"] == "Séance du jour proposée chez BlocParty."
    assert data["action"] is None


def test_post_chat_message_renvoie_l_action_en_attente_transitoire(
    client: TestClient, session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    client.post("/api/v1/seance/proposer", json={})
    seance_id = session.exec(select(Seance)).first().id
    monkeypatch.setattr(
        "api.chat._appel_llm",
        lambda messages: json.dumps(
            {
                "reponse": "Je te propose le 4x4, palier 1.",
                "action": {"type": "choisir", "seance_id": seance_id},
            },
            ensure_ascii=False,
        ),
    )

    res = client.post("/api/v1/chat/message", json={"message": "choisis pour moi"})

    assert res.status_code == 200
    assert res.json()["action"] == {
        "type": "choisir",
        "seance_id": seance_id,
        "blocage": None,
        "texte_libre": None,
        "gym_nom": None,
        "voie": None,
        "lieu": None,
        "realisation": None,
        "note": None,
        "niveau_fatigue": None,
        "date": None,
        "chutes": None,
        "pompe_max": None,
        "duree_minutes": None,
    }
    # L'action en attente n'a rien persisté : la séance est toujours « proposee ».
    assert session.exec(select(Seance)).first().statut == "proposee"


def test_post_chat_message_renvoie_une_action_forme_avec_niveau_fatigue(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Vague 2 (#76, docs/PRODUCT.md, intention 1) : « je suis crevé » → action ``forme`` avec un
    niveau d'effort 1-5, transitoire (rien d'écrit avant confirmation par tap)."""
    monkeypatch.setattr(
        "api.chat._appel_llm",
        lambda messages: json.dumps(
            {
                "reponse": "OK, on réduit le volume et on allonge les repos.",
                "action": {"type": "forme", "niveau_fatigue": 4},
            },
            ensure_ascii=False,
        ),
    )

    res = client.post("/api/v1/chat/message", json={"message": "je suis crevé aujourd'hui"})

    assert res.status_code == 200
    action = res.json()["action"]
    assert action["type"] == "forme"
    assert action["niveau_fatigue"] == 4


def test_post_chat_message_renvoie_une_action_croix_en_attente_sans_rien_ecrire(
    client: TestClient, session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ticket revue #39 : le chat peut formuler « saisir une croix » ; l'écriture elle-même passe
    par ``POST /api/v1/ticklist`` après confirmation par tap, jamais depuis le chat."""
    from db.models.ticklist import Ticklist

    monkeypatch.setattr(
        "api.chat._appel_llm",
        lambda messages: json.dumps(
            {
                "reponse": "J'enregistre ta croix sur « La Bleue » à BlocParty.",
                "action": {
                    "type": "croix",
                    "voie": "La Bleue",
                    "lieu": "BlocParty",
                    "realisation": "croix",
                    "note": "après 3 essais",
                },
            },
            ensure_ascii=False,
        ),
    )
    avant = len(session.exec(select(Ticklist)).all())

    res = client.post("/api/v1/chat/message", json={"message": "j'ai fait La Bleue !"})

    assert res.status_code == 200
    action = res.json()["action"]
    assert action["type"] == "croix"
    assert action["voie"] == "La Bleue"
    assert action["lieu"] == "BlocParty"
    assert action["realisation"] == "croix"
    assert action["note"] == "après 3 essais"
    # Aucune écriture depuis le chat : le carnet de croix est inchangé.
    assert len(session.exec(select(Ticklist)).all()) == avant


def test_post_chat_message_rejette_un_message_vide(client: TestClient) -> None:
    res = client.post("/api/v1/chat/message", json={"message": "   "})

    assert res.status_code == 400


def test_repondre_chat_renvoie_une_action_blocage_en_attente_sans_rien_ecrire(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ticket #39 : le chat peut formuler « déclarer un blocage » — l'action reste transitoire,
    aucun blocage n'est enregistré dans la Seance avant confirmation par tap."""
    client_proposition = propose_session(session, maintenant=MAINTENANT)
    seance_id = client_proposition.options[0].seance_id
    monkeypatch.setattr(
        "api.chat._appel_llm",
        lambda messages: json.dumps(
            {
                "reponse": "Le Kilter est en panne, je déclare le blocage.",
                "action": {"type": "blocage", "seance_id": seance_id, "blocage": "kilter_indisponible"},
            },
            ensure_ascii=False,
        ),
    )

    resultat = repondre_chat(session, "le kilter est en panne", maintenant=MAINTENANT)

    assert resultat.action is not None
    assert resultat.action.type == "blocage"
    assert resultat.action.blocage == "kilter_indisponible"
    # Aucune écriture : la séance n'a aucun blocage enregistré.
    assert session.get(Seance, seance_id).blocages == []


def test_repondre_chat_renvoie_une_action_proposer_avec_salle_sans_rien_creer(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ticket #39 : action « proposer » dans une autre salle — transitoire ; aucune salle ni
    séance n'est créée côté chat (l'écriture passe par POST /seance/proposer après confirmation)."""
    from db.models.gym import Gym

    monkeypatch.setattr(
        "api.chat._appel_llm",
        lambda messages: json.dumps(
            {
                "reponse": "Je te propose une séance à Annot.",
                "action": {"type": "proposer", "gym_nom": "Annot"},
            },
            ensure_ascii=False,
        ),
    )
    avant = len(session.exec(select(Seance)).all())

    resultat = repondre_chat(session, "propose à Annot", maintenant=MAINTENANT)

    assert resultat.action is not None
    assert resultat.action.type == "proposer"
    assert resultat.action.gym_nom == "Annot"
    assert session.exec(select(Gym).where(Gym.nom == "Annot")).all() == []
    assert len(session.exec(select(Seance)).all()) == avant


def test_post_chat_message_renvoie_503_quand_mistral_n_est_pas_configure(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ticket #39, scénario qui casse : pas de crédentiel Mistral → 503 explicite avec le
    détail, jamais un 500."""
    from utils.mistral import MistralNotConfiguredError

    def _pas_configure(*args, **kwargs):  # type: ignore[no-untyped-def]
        raise MistralNotConfiguredError("pas de clé")

    monkeypatch.setattr("api.routers.api.v1.chat.repondre_chat", _pas_configure)

    res = client.post("/api/v1/chat/message", json={"message": "hello"})

    assert res.status_code == 503
    assert "pas configuré" in res.json()["detail"]


def test_le_snapshot_filtre_les_blocages_ouverts_a_la_date_du_jour(session: Session) -> None:
    """Ticket #52 : « blocages ouverts » = séances proposee/choisie DU JOUR uniquement ;
    une séance d'hier avec blocage n'apparaît pas dans le snapshot."""
    from db.models.cycle_module import CycleModule

    module = session.exec(select(CycleModule)).one()
    session.add(
        Seance(
            date=MAINTENANT - timedelta(days=1),
            statut="choisie",
            cycle_module_id=module.id,
            gym_id=1,
            palier="1",
            blocages=["foule"],
        )
    )
    session.add(
        Seance(
            date=MAINTENANT,
            statut="proposee",
            cycle_module_id=module.id,
            gym_id=1,
            palier="1",
            blocages=["fatigue"],
        )
    )
    session.commit()

    snapshot = construire_snapshot(session, maintenant=MAINTENANT)

    assert [b["blocages"] for b in snapshot["blocages_ouverts"]] == [["fatigue"]]


def test_post_chat_message_renvoie_400_quand_le_workflow_leve_valueerror(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ticket #52 : un ValueError du workflow (donnée invalide) renvoie 400 avec le détail,
    avant le 502 générique — comme seance.py."""

    def _value_error(*args, **kwargs):  # type: ignore[no-untyped-def]
        raise ValueError("donnée invalide")

    monkeypatch.setattr("api.routers.api.v1.chat.repondre_chat", _value_error)

    res = client.post("/api/v1/chat/message", json={"message": "hello"})

    assert res.status_code == 400
    assert "donnée invalide" in res.json()["detail"]


def test_post_chat_message_renvoie_502_pour_une_erreur_inattendue(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ticket #52 : toute autre erreur retombe sur le 502 générique."""

    def _boom(*args, **kwargs):  # type: ignore[no-untyped-def]
        raise RuntimeError("boom")

    monkeypatch.setattr("api.routers.api.v1.chat.repondre_chat", _boom)

    res = client.post("/api/v1/chat/message", json={"message": "hello"})

    assert res.status_code == 502


def test_post_chat_message_renvoie_une_action_seance_realisee_avec_champs_structures(
    client: TestClient, session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Vague 3 (#78, intention 3) : « j'ai fait une séance sans l'app » → action structurée,
    transitoire (rien d'écrit avant confirmation par tap)."""
    monkeypatch.setattr(
        "api.chat._appel_llm",
        lambda messages: json.dumps(
            {
                "reponse": "Séance du 9 déc à Bréa : 4x4 palier 3, 1 chute, pompe max 7/10, 50 min.",
                "action": {
                    "type": "seance_realisee",
                    "date": "2026-12-09",
                    "gym_nom": "Bréa",
                    "chutes": 1,
                    "pompe_max": 7,
                    "duree_minutes": 50,
                    "texte_libre": "4x4 palier 3, 1 chute en série 2",
                },
            },
            ensure_ascii=False,
        ),
    )

    res = client.post("/api/v1/chat/message", json={"message": "j'ai fait une séance à Bréa hier"})

    assert res.status_code == 200
    action = res.json()["action"]
    assert action["type"] == "seance_realisee"
    assert action["gym_nom"] == "Bréa"
    assert action["chutes"] == 1
    assert action["pompe_max"] == 7
    # Rien n'est persisté avant confirmation par tap.
    assert session.exec(select(Seance).where(Seance.statut == "realisee")).first() is None


# --- Ticket #93 : AI_CHAT_MODEL en variable d'environnement (repli mistral-small-latest) ---


def test_modele_chat_from_env_utilise_ai_chat_model_quand_elle_est_definie() -> None:
    """Ticket #93, critère « le chat utilise AI_CHAT_MODEL quand elle est définie »."""
    from api.chat import modele_chat_from_env

    assert modele_chat_from_env({"AI_CHAT_MODEL": "mistral-large-latest"}) == "mistral-large-latest"


def test_modele_chat_from_env_repli_sur_mistral_small_latest_sans_la_variable() -> None:
    """Ticket #93, critère « sans variable définie, le repli mistral-small-latest s'applique »."""
    from api.chat import modele_chat_from_env

    assert modele_chat_from_env({}) == "mistral-small-latest"


def test_modele_chat_from_env_repli_aussi_si_la_variable_est_vide() -> None:
    """Ticket #93 : une variable vide ou blanche ne doit pas partir en modèle "" vers le provider."""
    from api.chat import modele_chat_from_env

    assert modele_chat_from_env({"AI_CHAT_MODEL": "   "}) == "mistral-small-latest"


def test_appel_llm_passe_ai_chat_model_au_provider_quand_elle_est_definie(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Ticket #93 : au seam d'appel LLM, le modèle transmis au provider est celui d'AI_CHAT_MODEL."""
    from unittest.mock import MagicMock

    from api import chat
    from api.ai import AiProvider

    monkeypatch.setenv("AI_CHAT_MODEL", "mistral-large-latest")
    fake_provider = MagicMock(spec=AiProvider)
    fake_provider.complete_chat.return_value = "réponse"
    monkeypatch.setattr("api.ai.ai_provider_from_env", lambda: fake_provider)

    messages = [{"role": "user", "content": "salut"}]

    assert chat._appel_llm(messages) == "réponse"
    fake_provider.complete_chat.assert_called_once_with(messages, model="mistral-large-latest")


def test_appel_llm_repli_sur_mistral_small_latest_sans_ai_chat_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Ticket #93 : sans AI_CHAT_MODEL, le modèle transmis au provider reste mistral-small-latest."""
    from unittest.mock import MagicMock

    from api import chat
    from api.ai import AiProvider

    monkeypatch.delenv("AI_CHAT_MODEL", raising=False)
    fake_provider = MagicMock(spec=AiProvider)
    fake_provider.complete_chat.return_value = "réponse"
    monkeypatch.setattr("api.ai.ai_provider_from_env", lambda: fake_provider)

    messages = [{"role": "user", "content": "salut"}]

    assert chat._appel_llm(messages) == "réponse"
    fake_provider.complete_chat.assert_called_once_with(messages, model="mistral-small-latest")


def test_post_chat_message_transmet_ai_chat_model_au_provider_quand_definie(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ticket #93, critère « le chat utilise AI_CHAT_MODEL quand elle est définie », au seam public HTTP.

    Tout le chemin endpoint → repondre_chat → _appel_llm → provider est exercé avec le vrai
    _appel_llm ; seul le provider est simulé. Le modèle transmis doit être celui d'AI_CHAT_MODEL.
    """
    from unittest.mock import MagicMock

    from api.ai import AiProvider

    monkeypatch.setenv("AI_CHAT_MODEL", "mistral-large-latest")
    fake_provider = MagicMock(spec=AiProvider)
    fake_provider.complete_chat.return_value = json.dumps(
        {"reponse": "Séance du jour proposée.", "action": None}, ensure_ascii=False
    )
    monkeypatch.setattr("api.ai.ai_provider_from_env", lambda: fake_provider)

    res = client.post("/api/v1/chat/message", json={"message": "Quoi de prévu ?"})

    assert res.status_code == 200
    assert res.json()["reponse"] == "Séance du jour proposée."
    fake_provider.complete_chat.assert_called_once()
    assert fake_provider.complete_chat.call_args.kwargs["model"] == "mistral-large-latest"


def test_post_chat_message_repli_mistral_small_latest_sans_ai_chat_model(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ticket #93, critère « sans variable définie, le repli mistral-small-latest s'applique », au seam HTTP."""
    from unittest.mock import MagicMock

    from api.ai import AiProvider

    monkeypatch.delenv("AI_CHAT_MODEL", raising=False)
    fake_provider = MagicMock(spec=AiProvider)
    fake_provider.complete_chat.return_value = json.dumps(
        {"reponse": "Séance du jour proposée.", "action": None}, ensure_ascii=False
    )
    monkeypatch.setattr("api.ai.ai_provider_from_env", lambda: fake_provider)

    res = client.post("/api/v1/chat/message", json={"message": "Quoi de prévu ?"})

    assert res.status_code == 200
    fake_provider.complete_chat.assert_called_once()
    assert fake_provider.complete_chat.call_args.kwargs["model"] == "mistral-small-latest"
