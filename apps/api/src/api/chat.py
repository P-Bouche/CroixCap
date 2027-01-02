"""Chatbot ancré sur l'état de l'app (ticket #39, ADR 0002).

Le LLM reçoit un **snapshot structuré et borné** de l'état de l'app (module actif, palier
actuel/proposé, dernières séances + CR, salle du jour + état, blocages ouverts, ExerciseDB classée
par domaine) + les **règles du protocole en system prompt**. Il ne voit que ce qu'on lui envoie.

v1 stateless côté LLM (pas de mémoire cachée) : chaque message repart du snapshot frais. Le chat ne
décide ni n'écrit **jamais** : toute décision/écriture passe par les workflows existants
(``propose_session``, ``adapt_session``, ``choisir_*``) appelés par les endpoints dédiés, avec
confirmation par tap côté UI. Le LLM formule une réponse + éventuellement UNE action en attente,
transitoire — jamais persistée ici.
"""

import json
import os
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlmodel import Session, select

from db.models.exercise_db import ExerciseDB
from db.models.gym import Gym
from db.models.seance import Seance
from db.workflows.propose_session import _filtre_du_jour, _module_actif, seance_du_jour

# Ticket #93 (plan v1 §6) : « quel modèle, où » est une configuration, jamais une réécriture
# (docs/PRODUCT.md, « Isolation de la couche modèle »). ``AI_CHAT_MODEL`` pilote le modèle de
# chat ; repli sur mistral-small-latest si la variable est absente ou vide. Sujet applicatif,
# distinct du banc de modèles des sous-agents : aucun modèle par défaut du harnais n'est touché.
AI_CHAT_MODEL_ENV = "AI_CHAT_MODEL"
MODELE_CHAT_REPLI = "mistral-small-latest"


def modele_chat_from_env(environ: dict[str, str] | None = None) -> str:
    """Résout le modèle de chat depuis ``AI_CHAT_MODEL`` (ticket #93).

    Repli sur ``MODELE_CHAT_REPLI`` si la variable est absente ou vide : sans configuration, le
    comportement est strictement identique à celui d'avant le ticket. ``environ`` est injectable
    pour les tests, sur le modèle d'``ai_provider_from_env``.
    """
    env = environ if environ is not None else os.environ
    return env.get(AI_CHAT_MODEL_ENV, "").strip() or MODELE_CHAT_REPLI


# Bornes du snapshot : le LLM ne voit que ce qu'on lui envoie.
MAX_SEANCES_SNAPSHOT = 5
MAX_EXERCICES_SNAPSHOT = 20

SYSTEM_PROMPT = """Tu es le chatbot de CroixCap, ancré sur le snapshot JSON de l'état de l'app (cycle, palier, salle du jour, séances, ExerciseDB).

Règles du protocole d'entraînement, à appliquer telles quelles, jamais réinterprétées :
- le palier monte d'un cran uniquement si la dernière séance est sans chute ;
- chute en série 1-2 = redescente immédiate du palier ;
- pompe >= 8/10 = repos allongé ;
- 48 h de récup minimum entre deux séances ;
- une seule variable change à la fois ;
- calibrage sur les bleus, jamais les rouges.

Tu ne décides rien et tu n'écris rien : toute décision/écriture passe par les workflows existants (proposition, choix, adaptation), déclenchés par l'utilisateur après confirmation. Tu formules une réponse courte en français + éventuellement UNE action en attente de confirmation.

Intentions du champ texte (docs/PRODUCT.md, Vague 2) :
- « Je suis en forme / crevé / avant-bras lourds » → action {"type": "forme", "niveau_fatigue": <1-5>}
  (1 = en pleine forme, 5 = crevé) : la carte s'ajuste (palier, repos, volume) via /seance/adapter,
  et ta réponse explique ce qui change et pourquoi ;
- « Je vais à [salle] ce soir » → action {"type": "proposer", "gym_nom": "<salle>"} : si la salle est
  inconnue, l'API renvoie des questions ciblées (questions_salle) que tu relayes à Paul pour
  construire le profil de la salle ;
- « J'ai fait [séance] sans l'app » (Vague 3) → action {"type": "seance_realisee", "date": "<YYYY-MM-DD>",
  "gym_nom": "<salle>", "palier": "<palier>", "chutes": <int>, "pompe_max": <0-10>, "duree_minutes": <int>,
  "note": "<texte libre>"} : la séance structurée est montrée à Paul pour validation avant écriture ;
- « CR de la séance en cours » (chutes, pompe, ressenti — Vague 3) → action {"type": "cr",
  "seance_id": <id d'une option du snapshot>, "texte_libre": "<CR en texte libre>"} : les règles du
  protocole s'appliquent telles quelles via /seance/adapter, une seule variable à la fois.

Réponds UNIQUEMENT en JSON valide, sans texte autour :
{"reponse": "...", "action": null}
ou
{"reponse": "...", "action": {"type": "choisir", "seance_id": <id d'une option du snapshot>}}
ou
{"reponse": "...", "action": {"type": "blocage", "blocage": "<blocage canonique>"}}
ou
{"reponse": "...", "action": {"type": "proposer", "gym_nom": "<salle>"}}
ou
{"reponse": "...", "action": {"type": "forme", "niveau_fatigue": <1-5>}}
ou
{"reponse": "...", "action": {"type": "seance_realisee", "date": "<YYYY-MM-DD>", "gym_nom": "<salle>", "chutes": <int>, "pompe_max": <0-10>}}
ou
{"reponse": "...", "action": {"type": "cr", "seance_id": <id>, "texte_libre": "<CR>"}}
ou
{"reponse": "...", "action": {"type": "croix", "voie": "<voie>", "lieu": "<salle>", "realisation": "croix" | "flash", "note": "<note éventuelle>"}}
"""

TYPES_ACTION = ("choisir", "blocage", "proposer", "forme", "seance_realisee", "cr", "croix")


@dataclass(frozen=True)
class ActionEnAttente:
    """L'action formulée par le LLM, en attente de confirmation par tap (jamais persistée ici)."""

    type: str
    seance_id: int | None = None
    blocage: str | None = None
    texte_libre: str | None = None
    gym_nom: str | None = None
    voie: str | None = None
    lieu: str | None = None
    realisation: str | None = None
    note: str | None = None
    niveau_fatigue: int | None = None
    # Vague 3 (#78) : intention 3 (séance hors app, champs structurés) — pompe_max = pompe max du CR.
    date: str | None = None
    chutes: int | None = None
    pompe_max: int | None = None
    duree_minutes: int | None = None


@dataclass(frozen=True)
class ReponseChat:
    reponse: str
    action: ActionEnAttente | None = None


def construire_snapshot(session: Session, maintenant: datetime | None = None) -> dict[str, Any]:
    """Le snapshot structuré envoyé au LLM : état borné, recalculé à chaque message (v1 stateless)."""
    maintenant = maintenant or datetime.now(UTC)
    module = _module_actif(session, maintenant)
    proposition = seance_du_jour(session, maintenant)
    seances_du_jour = session.exec(
        select(Seance)
        # Ticket #50 : « du jour » en heure de Paris (la variable porte enfin son nom).
        .where(
            Seance.cycle_module_id == module.id,
            Seance.statut.in_(["proposee", "choisie"]),
            *_filtre_du_jour(Seance.date, maintenant),
        )
        .order_by(Seance.id.desc())
    ).all()
    dernieres = session.exec(
        select(Seance)
        .where(Seance.cycle_module_id == module.id, Seance.statut == "realisee")
        .order_by(Seance.date.desc())
        .limit(MAX_SEANCES_SNAPSHOT)
    ).all()
    exercices = session.exec(
        select(ExerciseDB).order_by(ExerciseDB.domaine_radar, ExerciseDB.nom).limit(MAX_EXERCICES_SNAPSHOT)
    ).all()
    return {
        "maintenant": maintenant.isoformat(),
        "module_actif": {
            "nom": module.nom,
            "palier_actuel": module.palier_actuel,
            "palier_propose": proposition.palier_propose,
            "regles_progression": module.regles_progression,
        },
        "salle_du_jour": {
            "nom": proposition.gym_nom,
            "etat_du_jour": next(
                (
                    g.etat_du_jour
                    for g in session.exec(select(Gym).where(Gym.nom == proposition.gym_nom)).all()
                ),
                {},
            ),
        },
        "seance_du_jour": {
            "options": [
                {
                    "seance_id": o.seance_id,
                    "titre": o.titre,
                    "palier": o.palier,
                    "duree_minutes": o.duree_minutes,
                    "exercices": o.exercices,
                    "statut": o.statut,
                }
                for o in proposition.options
            ],
            "recuperation_restante_minutes": proposition.recuperation_restante_minutes,
            "repos_allonge": proposition.repos_allonge,
            "blocages_suggeres": proposition.blocages_suggeres,
        },
        "blocages_ouverts": [
            {"seance_id": s.id, "blocages": s.blocages, "adaptation_choisie": s.adaptation_choisie}
            for s in seances_du_jour
            if s.blocages
        ],
        "dernieres_seances": [
            {
                "date": s.date.isoformat(),
                "palier": s.palier,
                "chutes": s.chutes,
                "pompe_par_serie": s.pompe_par_serie,
                "blocages": s.blocages,
                "adaptation_choisie": s.adaptation_choisie,
            }
            for s in dernieres
        ],
        "exercise_db": [
            {
                "nom": ex.nom,
                "type": ex.type,
                "domaine_radar": ex.domaine_radar,
                "equipement": ex.equipement,
                "difficulte": ex.difficulte,
            }
            for ex in exercices
        ],
    }


def _appel_llm(messages: list[dict[str, str]]) -> str:
    """Un appel chat au LLM, isolé ici pour être simulé dans les tests.

    Toute la couche IA passe par l'interface unique ``AiProvider``
    (docs/PRODUCT.md, « Isolation de la couche modèle ») : le provider est choisi
    par configuration (``AI_PROVIDER``), cloud par défaut. Aucun changement de
    comportement observable en cloud. Le modèle est résolu par ``modele_chat_from_env``
    (``AI_CHAT_MODEL``, repli mistral-small-latest — ticket #93).
    """
    from api.ai import ai_provider_from_env

    return ai_provider_from_env().complete_chat(messages, model=modele_chat_from_env())


def _parser_reponse(brut: str) -> ReponseChat:
    """Extrait le JSON de la réponse du LLM ; repli sur le texte brut si elle n'est pas en JSON.

    Une action d'un type inconnu est ignorée : seul le workflow décide, jamais le texte du LLM.
    """
    candidats = [brut]
    bloc = re.search(r"```(?:json)?\s*(\{.*\})\s*```", brut, re.DOTALL)
    if bloc:
        candidats.insert(0, bloc.group(1))
    for candidat in candidats:
        try:
            data = json.loads(candidat)
        except (ValueError, TypeError):
            continue
        if not isinstance(data, dict) or not isinstance(data.get("reponse"), str):
            continue
        action_brute = data.get("action")
        action = None
        if isinstance(action_brute, dict) and action_brute.get("type") in TYPES_ACTION:
            action = ActionEnAttente(
                type=action_brute["type"],
                seance_id=action_brute.get("seance_id"),
                blocage=action_brute.get("blocage"),
                texte_libre=action_brute.get("texte_libre"),
                gym_nom=action_brute.get("gym_nom"),
                voie=action_brute.get("voie"),
                lieu=action_brute.get("lieu"),
                realisation=action_brute.get("realisation"),
                note=action_brute.get("note"),
                niveau_fatigue=action_brute.get("niveau_fatigue"),
                date=action_brute.get("date"),
                chutes=action_brute.get("chutes"),
                pompe_max=action_brute.get("pompe_max"),
                duree_minutes=action_brute.get("duree_minutes"),
            )
        return ReponseChat(reponse=data["reponse"], action=action)
    return ReponseChat(reponse=brut, action=None)


def repondre_chat(session: Session, message: str, maintenant: datetime | None = None) -> ReponseChat:
    """Formule la réponse du chatbot : snapshot frais + règles en system prompt + message de Paul.

    Lecture seule : ne crée ni ne modifie rien en base.
    """
    snapshot = construire_snapshot(session, maintenant)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": json.dumps(
                {"snapshot": snapshot, "message": message}, ensure_ascii=False
            ),
        },
    ]
    return _parser_reponse(_appel_llm(messages))
