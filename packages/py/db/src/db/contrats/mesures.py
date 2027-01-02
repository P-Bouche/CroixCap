"""Mesures de chaque famille physique — union discriminée par ``famille`` (Lot 1a, ticket #92).

Chaque famille a le contrat de SES mesures, repris tels quels de la table des grilles de
``docs/PRODUCT.md`` : ajouter une famille = écrire une grille, jamais modifier le formulaire.
La pompe (0-10) n'existe que dans les grilles qui la demandent (resi, aérobie) : la fournir à
une autre famille est rejetée (``extra="forbid"``), pas silencieusement ignorée.

Le miroir TypeScript/Zod de ces schémas vit dans ``apps/web/src/contrats/`` : même discriminateur,
mêmes champs, mêmes contraintes — un payload validé d'un côté l'est de l'autre.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator

from .commun import Effort, Pompe


class MesuresResi(BaseModel):
    """Endurance de force (resi) — grille de référence (PRODUCT.md) : pompe 0-10 au départ de
    chaque série, chutes par série, repos réels chronométrés, effort par série."""

    model_config = ConfigDict(extra="forbid")

    famille: Literal["resi"] = "resi"
    chutes_par_serie: list[Annotated[int, Field(ge=0, strict=True)]] = Field(min_length=1)
    pompe_par_serie: list[Pompe] = Field(min_length=1)
    repos_reels_minutes: Annotated[int, Field(ge=0, strict=True)] | None = None
    effort_par_serie: list[Effort] = Field(min_length=1)

    @model_validator(mode="after")
    def _une_entree_par_serie(self) -> "MesuresResi":
        # La grille relève pompe, chutes et effort au départ de CHAQUE série : une entrée par
        # série, des longueurs incohérentes ne doivent jamais être réinterprétées par chaque écran.
        longueurs = {
            len(self.chutes_par_serie),
            len(self.pompe_par_serie),
            len(self.effort_par_serie),
        }
        if len(longueurs) != 1:
            raise ValueError(
                "chutes_par_serie, pompe_par_serie et effort_par_serie doivent avoir la même "
                "longueur (une entrée par série)."
            )
        return self


class MesuresForceMax(BaseModel):
    """Force maximale, doigts/traction (PRODUCT.md) : charge ajoutée OU % du poids de corps,
    durée de suspension par essai, effort par série saisi à froid. PAS de pompe : la grille ne
    la demande pas."""

    model_config = ConfigDict(extra="forbid")

    famille: Literal["force_max"] = "force_max"
    charge_ajoutee_kg: Annotated[float, Field(ge=0)] | None = None
    charge_pct_poids_corps: Annotated[int, Field(ge=0, strict=True)] | None = None
    duree_suspension_secondes: list[Annotated[int, Field(gt=0, strict=True)]] = Field(min_length=1)
    effort_par_serie: list[Effort] = Field(min_length=1)  # saisi à froid

    @model_validator(mode="after")
    def _une_charge_au_moins(self) -> "MesuresForceMax":
        if self.charge_ajoutee_kg is None and self.charge_pct_poids_corps is None:
            raise ValueError(
                "Force maximale : renseigner la charge ajoutée (kg) ou le % du poids de corps."
            )
        return self


class RepetitionPuissance(BaseModel):
    """Une répétition de puissance alactique : réussite/échec + qualité de contact.

    « Qualité de contact » (PRODUCT.md) n'a pas d'échelle chiffrée validée dans le document :
    c'est un texte libre (canal des sensations fines) — l'agent n'invente pas d'échelle
    (gouvernance des grilles, PRODUCT.md).
    """

    model_config = ConfigDict(extra="forbid")

    reussite: bool
    qualite_contact: str | None = None


class MesuresPuissance(BaseModel):
    """Puissance alactique (PRODUCT.md) : réussite/échec par répétition, qualité de contact,
    volume faible saisi à froid. PAS de pompe : jamais sous fatigue."""

    model_config = ConfigDict(extra="forbid")

    famille: Literal["puissance"] = "puissance"
    repetitions: list[RepetitionPuissance] = Field(min_length=1)  # volume faible
    effort: Effort  # saisi à froid


class MesuresAerobie(BaseModel):
    """Capacité aérobie / continuité (PRODUCT.md) : durée de grimpe continue, pompe stable
    ressentie relevée début/milieu/fin, récupérations. La grille DEMANDE la pompe (cible 2-4/10,
    portée par ``ReglesAerobie``)."""

    model_config = ConfigDict(extra="forbid")

    famille: Literal["aerobie"] = "aerobie"
    duree_grimpe_continue_minutes: Annotated[int, Field(gt=0, strict=True)]
    pompe_relevee: list[Pompe] = Field(min_length=1, max_length=3)  # début / milieu / fin
    recuperations_minutes: list[Annotated[int, Field(ge=0, strict=True)]] = Field(default_factory=list)


#: Union discriminée des mesures par famille — le contrat de frontière web↔API (ticket #92).
MesuresFamille = Annotated[
    MesuresResi | MesuresForceMax | MesuresPuissance | MesuresAerobie,
    Field(discriminator="famille"),
]

#: Adapteur prêt à l'emploi pour valider un payload JSON brut (dict) contre l'union.
adapter_mesures_famille = TypeAdapter(MesuresFamille)
