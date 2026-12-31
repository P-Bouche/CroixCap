"""Provider cloud : la logique existante (appel Mistral via ``utils.mistral``), défaut.

Aucun changement de comportement observable : c'est exactement l'appel que faisait
``api.chat._appel_llm`` avant l'isolation.
"""

from api.ai.provider import AiProvider, AiProviderKind


class CloudAiProvider(AiProvider):
    def __init__(self) -> None:
        self._client = None

    @property
    def kind(self) -> AiProviderKind:
        return AiProviderKind.CLOUD

    @property
    def generates_text(self) -> bool:
        return True

    @property
    def is_stub(self) -> bool:
        return False

    def _get_client(self):
        if self._client is None:
            from utils.mistral import mistral_client

            self._client = mistral_client()
        return self._client

    def complete_chat(self, messages: list[dict[str, str]], model: str) -> str:
        reponse = self._get_client().chat.complete(model=model, messages=messages)
        contenu = reponse.choices[0].message.content
        if isinstance(contenu, str):
            return contenu
        return "".join(part.text for part in contenu if getattr(part, "type", None) == "text")
