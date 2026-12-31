"""Provider local : stub explicite, non implémenté à ce stade.

TODO(docs/PRODUCT.md, « Isolation de la couche modèle ») : WebGPU/WebLLM dans la PWA,
modèle à poids ouverts type Ministral, en secours hors ligne. Ne pas implémenter
maintenant : lever une erreur claire référençant la section du contrat si configuré.
"""

from api.ai.provider import AiProvider, AiProviderKind

_CONTRACT_SECTION = "docs/PRODUCT.md, « Isolation de la couche modèle »"
_NOT_IMPLEMENTED = (
    f"Provider local non implémenté à ce stade (stub explicite). "
    f"Voir {_CONTRACT_SECTION} : WebLLM/WebGPU, modèle type Ministral."
)


class LocalAiProvider(AiProvider):
    @property
    def kind(self) -> AiProviderKind:
        return AiProviderKind.LOCAL

    @property
    def generates_text(self) -> bool:
        return True

    @property
    def is_stub(self) -> bool:
        return True

    def complete_chat(self, messages: list[dict[str, str]], model: str) -> str:
        raise NotImplementedError(_NOT_IMPLEMENTED)
