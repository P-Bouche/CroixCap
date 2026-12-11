"""Provider cloud : la logique existante (appel Mistral), défaut.

Aucun changement de comportement observable par rapport à l'appel direct au modèle :
tous les appels existants au modèle cloud passent par cette implémentation.
"""

import json
from typing import Any

from api.ai.provider import AiProviderKind
from api.ai.provider import AiProvider, CoachingComment, ParsedSession, SessionSignals

DEFAULT_MODEL = "mistral-large-latest"


class CloudAiProvider(AiProvider):
    kind = AiProviderKind.CLOUD

    def __init__(self, model: str = DEFAULT_MODEL) -> None:
        self._model = model
        self._client: Any = None

    @property
    def generates_text(self) -> bool:
        return True

    @property
    def is_stub(self) -> bool:
        return False

    def _get_client(self) -> Any:
        if self._client is None:
            from utils.mistral import mistral_client

            self._client = mistral_client()
        return self._client

    async def _complete(self, system_prompt: str, user_text: str) -> str:
        client = self._get_client()
        response = await client.chat.complete_async(
            model=self._model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_text},
            ],
        )
        return response.choices[0].message.content

    async def parse_free_text_session(self, free_text: str) -> ParsedSession:
        raw = await self._complete(
            "Tu convertis un récit de séance d'escalade en JSON structuré. "
            "Réponds uniquement en JSON avec les champs 'type_seance' et 'details'.",
            free_text,
        )
        data = json.loads(raw)
        return ParsedSession(
            type_seance=data.get("type_seance", "séance libre"),
            details=data.get("details", {}),
        )

    async def extract_signals(self, free_text: str) -> SessionSignals:
        raw = await self._complete(
            "Tu extrais les signaux de sensations fines d'un texte de grimpeur. "
            "Réponds uniquement en JSON avec un champ 'signals' (liste de chaînes).",
            free_text,
        )
        data = json.loads(raw)
        return SessionSignals(signals=list(data.get("signals", [])))

    async def coaching_comment(self, context: str) -> CoachingComment:
        text = await self._complete(
            "Tu es le coach de l'app CroixCap. Commentaire de 1 à 3 phrases, en français, "
            "honnête et ancré sur les règles du protocole.",
            context,
        )
        return CoachingComment(text=text)
