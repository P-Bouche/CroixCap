"""Chatbot ancré sur l'état de l'app (ticket #39, ADR 0002).

``POST /api/v1/chat/message`` fait tourner le workflow LLM ``api.chat.repondre_chat`` : snapshot
structuré borné + règles du protocole en system prompt. Le chat ne décide ni n'écrit jamais — il
renvoie une réponse + éventuellement une action **en attente de confirmation par tap** ; l'écriture
elle-même passe par les endpoints existants (``/seance/choisir``, ``/seance/adapter``, …).
"""

from api.chat import ReponseChat, repondre_chat
from api.routers.api.v1.seance import session_db
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session
from utils.mistral import MistralNotConfiguredError

router = APIRouter()


class MessageChat(BaseModel):
    """Le message libre de Paul, envoyé avec le snapshot frais de l'état de l'app."""

    message: str


class ActionEnAttenteDTO(BaseModel):
    """L'action formulée par le LLM, transitoire : à confirmer par tap avant toute écriture."""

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
    date: str | None = None
    chutes: int | None = None
    pompe_max: int | None = None
    duree_minutes: int | None = None
    radar: dict[str, dict[str, int]] | None = None


class ReponseChatDTO(BaseModel):
    reponse: str
    action: ActionEnAttenteDTO | None = None


def _to_dto(resultat: ReponseChat) -> ReponseChatDTO:
    action = resultat.action
    return ReponseChatDTO(
        reponse=resultat.reponse,
        action=ActionEnAttenteDTO(**vars(action)) if action is not None else None,
    )


@router.post(
    "/message",
    operation_id="chat_message",
    summary="Répond à un message du chat ancré sur l'état de l'app (lecture seule, action en attente de confirmation)",
)
def post_message_chat(request: MessageChat, session: Session = Depends(session_db)) -> ReponseChatDTO:
    if not request.message.strip():
        raise HTTPException(status_code=400, detail="Message vide.")
    try:
        resultat = repondre_chat(session, request.message)
    except MistralNotConfiguredError as erreur:
        raise HTTPException(
            status_code=503, detail="Le chatbot n'est pas configuré (pas de crédentiel Mistral)."
        ) from erreur
    except ValueError as erreur:
        raise HTTPException(status_code=400, detail=str(erreur)) from erreur
    except Exception as erreur:
        raise HTTPException(
            status_code=502, detail="Le chatbot a échoué à répondre."
        ) from erreur
    return _to_dto(resultat)
