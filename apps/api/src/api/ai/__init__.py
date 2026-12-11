"""Couche IA isolée derrière une interface unique de fournisseur (provider).

Règle de structure (docs/PRODUCT.md, « Isolation de la couche modèle ») : toute la
couche IA passe par ``AiProvider``. Trois implémentations : cloud (défaut), local
(stub explicite, WebLLM/WebGPU à venir), dégradé (aucun texte généré). Le choix du
provider est un paramètre de configuration, jamais une réécriture.
"""

from api.ai.config import ai_provider_from_env
from api.ai.provider import AiProviderKind
from api.ai.provider import (
    AiProvider,
    CoachingComment,
    ParsedSession,
    SessionSignals,
    TextUnavailableError,
)
from api.ai.providers.cloud import CloudAiProvider
from api.ai.providers.degraded import DegradedAiProvider
from api.ai.providers.local import LocalAiProvider

__all__ = [
    "AiProvider",
    "AiProviderKind",
    "CloudAiProvider",
    "CoachingComment",
    "DegradedAiProvider",
    "LocalAiProvider",
    "ParsedSession",
    "SessionSignals",
    "TextUnavailableError",
    "ai_provider_from_env",
]
