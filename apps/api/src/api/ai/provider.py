"""Interface unique de la couche IA.

Règle de structure (docs/PRODUCT.md, « Isolation de la couche modèle ») : toute la
couche IA passe par ``AiProvider``. Le seul appel réel de la couche IA est l'appel
chat du chatbot (``api.chat.repondre_chat``), qui couvre exactement les trois usages
du contrat :

- parsing d'un texte libre en séance structurée (intention « séance faite sans l'app ») ;
- extraction de signaux de ressenti (intention « CR en texte libre ») ;
- commentaire de coaching (la réponse conversationnelle).

Invariant : un provider ne peut jamais écrire dans le protocole sans validation
explicite (décisions 6 et 7 du contrat). L'appel chat retourne du texte ; c'est le
workflow appelant qui décide, jamais le texte du LLM.
"""

from abc import ABC, abstractmethod
from enum import StrEnum


class AiProviderKind(StrEnum):
    CLOUD = "cloud"
    LOCAL = "local"
    DEGRADED = "degraded"


class TextUnavailableError(RuntimeError):
    """Le texte IA est indisponible (mode dégradé hors ligne)."""


class AiProvider(ABC):
    """Interface unique de fournisseur IA. « Quel modèle, où » est une configuration."""

    @property
    @abstractmethod
    def kind(self) -> AiProviderKind: ...

    @property
    @abstractmethod
    def generates_text(self) -> bool:
        """Ce provider produit-il du texte généré ? False en mode dégradé."""

    @property
    @abstractmethod
    def is_stub(self) -> bool:
        """Ce provider est-il un stub explicite (non implémenté à ce stade) ?"""

    @abstractmethod
    def complete_chat(self, messages: list[dict[str, str]], model: str) -> str:
        """Un appel chat au modèle. ``messages`` : liste de {"role", "content"}.

        Retourne le contenu texte de la première réponse. Couvre les trois usages
        réels de la couche IA (parsing texte libre, extraction de signaux,
        commentaire de coaching), tous servis par ``api.chat.repondre_chat``.
        """
