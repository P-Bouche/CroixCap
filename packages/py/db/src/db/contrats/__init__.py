"""Contrats typés par famille physique (Lot 1a, ticket #92).

Point d'entrée unique des schémas qui valident les payloads à la frontière web↔API et les champs
JSON libres du domaine (``CycleModule.regles_progression``, ``Protocole.valeurs``) :

- :mod:`.commun` — familles, effort 5 niveaux, pompe 0-10, provenance ;
- :mod:`.mesures` — union discriminée des mesures de chaque famille ;
- :mod:`.actions` — union discriminée des actions d'adaptation de chaque famille ;
- :mod:`.regles` — schéma validé de ``CycleModule.regles_progression`` par famille ;
- :mod:`.protocole` — schéma validé de ``Protocole.valeurs`` + provenance.

Le miroir TypeScript/Zod de ces contrats vit dans ``apps/web/src/contrats/``.
"""

from .commun import (
    POMPE_MAX,
    POMPE_MIN,
    RECUPERATION_MIN_HEURES,
    SEUIL_POMPE_ALERTE,
    Effort,
    Famille,
    Pompe,
    Provenance,
)

__all__ = [
    "POMPE_MAX",
    "POMPE_MIN",
    "RECUPERATION_MIN_HEURES",
    "SEUIL_POMPE_ALERTE",
    "Effort",
    "Famille",
    "Pompe",
    "Provenance",
]
