"""Constantes et types communs aux contrats de famille (Lot 1a, ticket #92).

Sources de vérité : ``docs/PRODUCT.md`` (table des grilles, décisions figées du 10 déc. 2026 :
effort en 5 niveaux, jamais de RPE chiffré) et ``GLOSSARY.md`` (pompe 0-10, seuil d'alerte 8/10,
récup 48 h minimum). Le code encode ces règles telles quelles, sans les réinterpréter.
"""

from enum import StrEnum
from typing import Annotated

from pydantic import Field


class Famille(StrEnum):
    """Les 4 familles physiques qui tournent en blocs (``docs/PRODUCT.md``, « Dominante »).

    Seules ces 4 familles ont un contrat en Lot 1a : technique, mental, tactique et conditioning
    n'ont pas de grille validée (gouvernance des grilles, ``docs/PRODUCT.md``).
    """

    RESI = "resi"  # endurance de force (puissance-endurance, dont le 4x4) — grille de référence
    FORCE_MAX = "force_max"  # force maximale (doigts, traction)
    PUISSANCE = "puissance"  # puissance alactique
    AEROBIE = "aerobie"  # capacité aérobie (continuité)


FAMILLES_LABELS_FR: dict[Famille, str] = {
    Famille.RESI: "Endurance de force (resi)",
    Famille.FORCE_MAX: "Force maximale",
    Famille.PUISSANCE: "Puissance (alactique)",
    Famille.AEROBIE: "Capacité aérobie (continuité)",
}


class Effort(StrEnum):
    """Mesure unique d'effort ressenti — 5 niveaux, jamais de RPE chiffré visible (PRODUCT.md).

    C'est la « fatigue générale » du ticket #92 : exactement 5 niveaux, pas un de plus, pas de
    valeur chiffrée. Correspondance avec l'ancien champ ``niveau_fatigue`` (1-5) du flux chat :
    1 = léger … 5 = max.
    """

    LEGER = "leger"
    MODERE = "modere"
    DUR = "dur"
    TRES_DUR = "tres_dur"
    MAX = "max"


EFFORT_LABELS_FR: dict[Effort, str] = {
    Effort.LEGER: "léger",
    Effort.MODERE: "modéré",
    Effort.DUR: "dur",
    Effort.TRES_DUR: "très dur",
    Effort.MAX: "max",
}

POMPE_MIN = 0
POMPE_MAX = 10
SEUIL_POMPE_ALERTE = 8  # pompe notée 0-10 ; à 8/10 et au-delà, repos allongé (GLOSSARY)

#: La pompe, quand la grille de la famille la demande : un entier de 0 à 10, rien d'autre.
#: ``strict=True`` : pas de coercion (« "8" » ou 7.5 sont refusés à la frontière, pas arrondis).
Pompe = Annotated[int, Field(ge=POMPE_MIN, le=POMPE_MAX, strict=True)]

RECUPERATION_MIN_HEURES = 48  # repos obligatoire entre deux séances (GLOSSARY « Récup »)


class Provenance(StrEnum):
    """Provenance d'une valeur du protocole (PRODUCT.md, Temps 3) : en cas de conflit, le choix
    personnel gagne."""

    LITTERATURE = "litterature"  # défaut issu de la littérature d'entraînement
    TEST = "test"  # résultat d'un test (état des lieux, ritual de test)
    PERSONNEL = "personnel"  # choix personnel de Paul
