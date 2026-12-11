"""Provider dégradé : aucun texte généré, la carte et les règles déterministes restent
fonctionnelles, message honnête « texte indisponible hors ligne ».

Le cœur déterministe (règles des grilles, paliers, protocole, carte) fonctionne sans
aucune couche IA : ce provider ne bloque rien, il ne génère juste aucun texte.
"""

from api.ai.provider import AiProviderKind
from api.ai.provider import (
    AiProvider,
    CoachingComment,
    ParsedSession,
    SessionSignals,
    TextUnavailableError,
)

TEXT_UNAVAILABLE_MESSAGE = "texte indisponible hors ligne"


class DegradedAiProvider(AiProvider):
    kind = AiProviderKind.DEGRADED

    @property
    def generates_text(self) -> bool:
        return False

    @property
    def is_stub(self) -> bool:
        return False

    async def parse_free_text_session(self, free_text: str) -> ParsedSession:
        raise TextUnavailableError(TEXT_UNAVAILABLE_MESSAGE)

    async def extract_signals(self, free_text: str) -> SessionSignals:
        raise TextUnavailableError(TEXT_UNAVAILABLE_MESSAGE)

    async def coaching_comment(self, context: str) -> CoachingComment:
        return CoachingComment(text=TEXT_UNAVAILABLE_MESSAGE)
