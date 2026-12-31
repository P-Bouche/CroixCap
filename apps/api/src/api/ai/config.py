"""Configuration du fournisseur IA. « Quel modèle, où » est un paramètre, jamais une réécriture."""

import os

from api.ai.provider import AiProvider, AiProviderKind
from api.ai.providers.cloud import CloudAiProvider
from api.ai.providers.degraded import DegradedAiProvider
from api.ai.providers.local import LocalAiProvider

AI_PROVIDER_ENV = "AI_PROVIDER"


def ai_provider_from_env(environ: dict[str, str] | None = None) -> AiProvider:
    """Construit le provider IA depuis la configuration. Cloud par défaut."""
    env = environ if environ is not None else os.environ
    kind = env.get(AI_PROVIDER_ENV, AiProviderKind.CLOUD.value).strip().lower()
    match kind:
        case AiProviderKind.CLOUD:
            return CloudAiProvider()
        case AiProviderKind.LOCAL:
            return LocalAiProvider()
        case AiProviderKind.DEGRADED:
            return DegradedAiProvider()
        case _:
            raise ValueError(
                f"{AI_PROVIDER_ENV}={kind!r} inconnu : attendu "
                f"{AiProviderKind.CLOUD.value!r}, {AiProviderKind.LOCAL.value!r} ou {AiProviderKind.DEGRADED.value!r}."
            )
