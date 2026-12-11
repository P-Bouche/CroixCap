"""Interface unique de la couche IA et ses modèles de données.

Règle de structure (docs/PRODUCT.md, « Isolation de la couche modèle ») : toute la
couche IA passe par ``AiProvider``. Les trois usages réels couverts, et eux seuls :
- ``parse_free_text_session`` : parsing d'un texte libre en séance structurée ;
- ``extract_signals`` : extraction de signaux de sensations fines ;
- ``coaching_comment`` : commentaire de coaching.

Invariant : un provider ne peut jamais écrire dans le protocole sans validation
explicite (décisions 6 et 7 du contrat). Les méthodes retournent des objets à
valider, jamais un effet de bord.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import StrEnum


class AiProviderKind(StrEnum):
    CLOUD = "cloud"
    LOCAL = "local"
    DEGRADED = "degraded"


class TextUnavailableError(RuntimeError):
    """Le texte IA est indisponible (mode dégradé hors ligne)."""


@dataclass(frozen=True)
class ParsedSession:
    """Séance structurée extraite d'un texte libre, soumise à validation avant écriture."""

    type_seance: str
    details: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class SessionSignals:
    """Signaux extraits d'un texte libre de ressenti (sur-grip, pieds qui glissent...)."""

    signals: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class CoachingComment:
    """Commentaire de coaching. Le texte porte le raisonnement, la carte porte l'état."""

    text: str


class AiProvider(ABC):
    """Interface unique de fournisseur IA. « Quel modèle, où » est une configuration."""

    @property
    @abstractmethod
    def generates_text(self) -> bool:
        """Ce provider produit-il du texte généré ? False en mode dégradé."""

    @property
    @abstractmethod
    def is_stub(self) -> bool:
        """Ce provider est-il un stub explicite (non implémenté à ce stade) ?"""

    @abstractmethod
    async def parse_free_text_session(self, free_text: str) -> ParsedSession:
        """Convertit un texte libre en séance structurée (proposition, à valider)."""

    @abstractmethod
    async def extract_signals(self, free_text: str) -> SessionSignals:
        """Extrait les signaux de sensations fines d'un texte libre."""

    @abstractmethod
    async def coaching_comment(self, context: str) -> CoachingComment:
        """Produit un commentaire de coaching (1 à 3 phrases)."""
