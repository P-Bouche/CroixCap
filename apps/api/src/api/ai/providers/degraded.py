"""Provider dégradé : aucun texte généré, la carte et les règles déterministes restent
fonctionnelles, message honnête « texte indisponible hors ligne ».

Le cœur déterministe (règles des grilles, paliers, protocole, carte) fonctionne sans
aucune couche IA : ce provider ne bloque pas le reste de l'app.
"""

from api.ai.provider import AiProvider, AiProviderKind, TextUnavailableError

TEXT_UNAVAILABLE_MESSAGE = "texte indisponible hors ligne"


class DegradedAiProvider(AiProvider):
    @property
    def kind(self) -> AiProviderKind:
        return AiProviderKind.DEGRADED

    @property
    def generates_text(self) -> bool:
        return False

    @property
    def is_stub(self) -> bool:
        return False

    def complete_chat(self, messages: list[dict[str, str]], model: str) -> str:
        raise TextUnavailableError(TEXT_UNAVAILABLE_MESSAGE)
