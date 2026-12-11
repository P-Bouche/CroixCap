"""Provider local : stub explicite, non implémenté à ce stade.

TODO(docs/PRODUCT.md, « Isolation de la couche modèle ») : WebGPU/WebLLM dans la PWA,
modèle à poids ouverts type Ministral, en secours hors ligne. Ne pas implémenter
maintenant : lever une erreur claire référençant la section du contrat si configuré.
"""

from api.ai.provider import AiProviderKind
from api.ai.provider import AiProvider, CoachingComment, ParsedSession, SessionSignals

_CONTRACT_SECTION = "docs/PRODUCT.md, « Isolation de la couche modèle »"
_NOT_IMPLEMENTED = (
    f"Provider local non implémenté à ce stade (stub explicite). "
    f"Voir {_CONTRACT_SECTION} : WebLLM/WebGPU, modèle type Ministral."
)


class LocalAiProvider(AiProvider):
    kind = AiProviderKind.LOCAL

    @property
    def generates_text(self) -> bool:
        return True

    @property
    def is_stub(self) -> bool:
        return True

    async def parse_free_text_session(self, free_text: str) -> ParsedSession:
        raise NotImplementedError(_NOT_IMPLEMENTED)

    async def extract_signals(self, free_text: str) -> SessionSignals:
        raise NotImplementedError(_NOT_IMPLEMENTED)

    async def coaching_comment(self, context: str) -> CoachingComment:
        raise NotImplementedError(_NOT_IMPLEMENTED)
