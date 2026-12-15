"""Couche IA isolée derrière une interface unique de fournisseur (provider).

Règle de structure (docs/PRODUCT.md, « Isolation de la couche modèle ») : toute la
couche IA passe par ``AiProvider``. Trois implémentations : cloud (défaut), local
(stub explicite, WebLLM/WebGPU à venir), dégradé (aucun texte généré). Le choix du
provider est un paramètre de configuration, jamais une réécriture.
"""

from api.ai.config import AiProviderKind, ai_provider_from_env
from api.ai.provider import AiProvider, TextUnavailableError

__all__ = [
    "AiProvider",
    "AiProviderKind",
    "TextUnavailableError",
    "ai_provider_from_env",
]
