"""Schéma validé de ``CycleModule.regles_progression`` — union discriminée par ``famille``
(Lot 1a, ticket #92, AC4).

Le champ est un JSON libre en base : il n'est plus lu ni écrit qu'à travers ces schémas. Chaque
famille encode SES règles d'adaptation telles quelles (table des grilles de ``docs/PRODUCT.md``,
seed ``REGLES_RESI`` pour la resi) : une valeur qui dévie du protocole est rejetée à la
frontière, jamais réinterprétée différemment par chaque écran. Une règle qui change se change
dans ce contrat (change control, ``docs/PROCESS.md``), pas dans un JSON à la main.

Le miroir TypeScript/Zod vit dans ``apps/web/src/contrats/regles.ts``.
"""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator

from .commun import Pompe


class ReglesResi(BaseModel):
    """Grille resi (endurance de force) — la grille de référence, celle de Paul.

    Les valeurs sont les règles du protocole encodées telles quelles (seed ``REGLES_RESI``,
    GLOSSARY.md) : palier qui monte uniquement sans chute, chute en série 1-2 = redescente
    immédiate, pompe 0-10 avec seuil d'alerte à 8/10, 48 h de récup minimum, une seule variable
    à la fois, calibrage sur les bleus jamais les rouges.
    """

    model_config = ConfigDict(extra="forbid")

    famille: Literal["resi"] = "resi"
    protocole: Literal["4x4"]
    paliers: Literal["1 à complet"]
    calibrage: Literal["bleus, jamais les rouges"]
    progression: Literal["palier +1 si la séance est sans chute"]
    chute: Literal["chute en série 1-2 → redescente immédiate du palier"]
    recuperation: Literal["48 h minimum entre deux séances"]
    pompe: Literal["notée 0-10, seuil d'alerte à 8/10 (repos allongé)"]
    adaptation: Literal["une seule variable à la fois"]


class ReglesForceMax(BaseModel):
    """Force maximale (PRODUCT.md) : toujours frais, progression conservatrice, douleur = arrêt."""

    model_config = ConfigDict(extra="forbid")

    famille: Literal["force_max"] = "force_max"
    fraicheur: Literal["Toujours frais"]
    progression: Literal["progression conservatrice"]
    douleur: Literal["douleur = arrêt, pas ajustement"]


class ReglesPuissance(BaseModel):
    """Puissance alactique (PRODUCT.md) : stop quand la qualité baisse, jamais sous fatigue."""

    model_config = ConfigDict(extra="forbid")

    famille: Literal["puissance"] = "puissance"
    stop: Literal["Stop quand la qualité baisse, pas quand l'échec s'accumule"]
    fatigue: Literal["jamais sous fatigue"]


class ReglesAerobie(BaseModel):
    """Capacité aérobie / continuité (PRODUCT.md) : pompe cible 2-4/10 (défaut de littérature,
    ajustable en choix personnel), niveau en dessous si la cible est dépassée."""

    model_config = ConfigDict(extra="forbid")

    famille: Literal["aerobie"] = "aerobie"
    pompe_cible_min: Pompe = 2
    pompe_cible_max: Pompe = 4
    regle_pompe: Literal["Si la pompe dépasse la cible, niveau en dessous"]
    regle_duree: Literal["calibrer pour tenir la durée cible"]

    @model_validator(mode="after")
    def _cible_coherente(self) -> "ReglesAerobie":
        if self.pompe_cible_min > self.pompe_cible_max:
            raise ValueError(
                "la cible de pompe est incohérente : le min ne peut pas dépasser le max."
            )
        return self


#: Union discriminée des règles de progression par famille.
ReglesProgression = Annotated[
    ReglesResi | ReglesForceMax | ReglesPuissance | ReglesAerobie,
    Field(discriminator="famille"),
]

_adapter_regles = TypeAdapter(ReglesProgression)


def valider_regles_progression(
    donnees: dict[str, Any],
) -> ReglesResi | ReglesForceMax | ReglesPuissance | ReglesAerobie:
    """Valide le JSON ``regles_progression`` contre le contrat de sa famille (ticket #92, AC4).

    Lève ``ValidationError`` si le payload ne respecte pas le protocole : c'est le point unique
    de lecture/écriture du champ, partagé par le seed, les workflows, le snapshot du chat et
    l'API — jamais une réinterprétation propre à chaque écran.
    """
    return _adapter_regles.validate_python(donnees)
