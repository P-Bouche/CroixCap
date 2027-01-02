"""Actions d'adaptation de chaque famille — union discriminée par ``type`` (Lot 1a, ticket #92).

Les actions sont les règles d'adaptation de la table des grilles de ``docs/PRODUCT.md``,
encodées telles quelles en payloads typés : chaque action déclare LA seule variable qu'elle
change (« une seule variable à la fois », règle du protocole resi étendue à toutes les grilles),
et ses paramètres sont contraints par la règle elle-même (série 1-2, seuil pompe 8/10, pompe au-
dessus de la cible…). Une action hors de sa famille ou hors de ses limites est rejetée.

Le miroir TypeScript/Zod vit dans ``apps/web/src/contrats/actions.ts``.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator

from .commun import POMPE_MAX, SEUIL_POMPE_ALERTE, Pompe


class ActionRedescentePalier(BaseModel):
    """Resi — « chute en série 1-2 = un cran vers le bas sans négocier » (PRODUCT.md)."""

    model_config = ConfigDict(extra="forbid")

    famille: Literal["resi"] = "resi"
    type: Literal["redescente_palier"] = "redescente_palier"
    variable: Literal["palier"] = "palier"
    serie_chute: Annotated[int, Field(ge=1, le=2, strict=True)]  # la règle ne vise que les séries 1-2
    crans: Literal[1] = 1  # « un cran », sans négocier


class ActionReposAllonge(BaseModel):
    """Resi — « pompe ≥ 8/10 = repos allongé » (GLOSSARY, PRODUCT.md)."""

    model_config = ConfigDict(extra="forbid")

    famille: Literal["resi"] = "resi"
    type: Literal["repos_allonge"] = "repos_allonge"
    variable: Literal["repos"] = "repos"
    pompe: Annotated[int, Field(ge=SEUIL_POMPE_ALERTE, le=POMPE_MAX, strict=True)]


class ActionNiveauEnDessous(BaseModel):
    """Aérobie — « si la pompe dépasse la cible, niveau en dessous » (PRODUCT.md)."""

    model_config = ConfigDict(extra="forbid")

    famille: Literal["aerobie"] = "aerobie"
    type: Literal["niveau_en_dessous"] = "niveau_en_dessous"
    variable: Literal["niveau"] = "niveau"
    pompe_relevee: Pompe
    pompe_cible_max: Pompe = 4  # cible 2-4/10, défaut de littérature (PRODUCT.md)

    @model_validator(mode="after")
    def _la_pompe_doit_depasser_la_cible(self) -> "ActionNiveauEnDessous":
        if self.pompe_relevee <= self.pompe_cible_max:
            raise ValueError(
                "niveau_en_dessous ne s'applique que si la pompe dépasse la cible "
                f"(relevée {self.pompe_relevee}, cible max {self.pompe_cible_max})."
            )
        return self


class ActionArretDouleur(BaseModel):
    """Force maximale — « douleur = arrêt, pas ajustement » (PRODUCT.md) ; la douleur tendineuse
    se distingue de la fatigue."""

    model_config = ConfigDict(extra="forbid")

    famille: Literal["force_max"] = "force_max"
    type: Literal["arret_douleur"] = "arret_douleur"
    variable: Literal["arret"] = "arret"
    motif: Literal["douleur_tendineuse"] = "douleur_tendineuse"


class ActionFinSeanceQualite(BaseModel):
    """Puissance — « stop quand la qualité baisse, pas quand l'échec s'accumule » (PRODUCT.md)."""

    model_config = ConfigDict(extra="forbid")

    famille: Literal["puissance"] = "puissance"
    type: Literal["fin_seance_qualite"] = "fin_seance_qualite"
    variable: Literal["arret"] = "arret"
    motif: Literal["qualite_degradee"] = "qualite_degradee"


#: Union discriminée des actions d'adaptation — le contrat de frontière web↔API (ticket #92).
#: Le discriminateur est ``type`` (unique par action) ; chaque action porte sa ``famille``.
ActionAdaptation = Annotated[
    ActionRedescentePalier
    | ActionReposAllonge
    | ActionNiveauEnDessous
    | ActionArretDouleur
    | ActionFinSeanceQualite,
    Field(discriminator="type"),
]

#: Adapteur prêt à l'emploi pour valider un payload JSON brut (dict) contre l'union.
adapter_action_adaptation = TypeAdapter(ActionAdaptation)

#: Les actions d'adaptation de chaque famille, telles que sa grille les définit (PRODUCT.md).
#: Une famille sans action n'a pas de règle d'adaptation encodée — le contrat le rend visible.
ACTIONS_PAR_FAMILLE: dict[str, tuple[str, ...]] = {
    "resi": ("redescente_palier", "repos_allonge"),
    "force_max": ("arret_douleur",),
    "puissance": ("fin_seance_qualite",),
    "aerobie": ("niveau_en_dessous",),
}
