"""Schéma validé de ``Protocole.valeurs`` + provenance (Lot 1a, ticket #92, AC4).

``Protocole.valeurs`` est un JSON libre en base : il n'est plus lu ni écrit qu'à travers
``ValeursProtocole``. Les clés sont celles du Temps 3 de ``docs/PRODUCT.md`` (niveau de départ,
objectif daté, calendrier hebdomadaire réel, dominante, valeurs personnalisées des grilles,
contraintes dures) ; toute clé inconnue est rejetée — une nouvelle valeur de protocole s'ajoute à
ce contrat, jamais en JSON libre. Chaque valeur porte sa provenance (littérature, test ou choix
personnel — en cas de conflit, le choix personnel gagne).

Le miroir TypeScript/Zod vit dans ``apps/web/src/contrats/regles.ts``.
"""

from datetime import date
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from .commun import RECUPERATION_MIN_HEURES, Famille, Provenance
from .regles import ReglesProgression


class ValeursProtocole(BaseModel):
    """Les valeurs d'une version du protocole personnel, validées (PRODUCT.md, Temps 3)."""

    model_config = ConfigDict(extra="forbid")

    palier_depart: str | None = None  # niveau de départ du cycle, ex. « 1 »
    objectif: str | None = None  # objectif principal
    objectif_date: date | None = None  # objectif daté : la borne du macrocycle
    dominante: Famille | None = None  # dominante du bloc courant (4 familles physiques)
    seances_par_semaine: Annotated[int, Field(ge=1, le=3, strict=True)] | None = None
    # Volume hebdomadaire flexible : 1 à 3 séances (PRODUCT.md, décisions figées).
    recuperation_heures_min: Annotated[int, Field(ge=RECUPERATION_MIN_HEURES, strict=True)] | None = None
    # Contrainte dure : 48 h de récup minimum entre deux séances (GLOSSARY).
    calibrage: Literal["bleus"] | None = None  # calibrage sur les bleus, jamais les rouges
    grilles: list[ReglesProgression] | None = None
    # Valeurs personnalisées des grilles : des règles validées par famille, pas du JSON libre.


def valider_version_protocole(
    valeurs: dict[str, Any], provenance: dict[str, Any]
) -> tuple[ValeursProtocole, dict[str, Provenance]]:
    """Valide le couple (valeurs, provenance) d'une version de protocole (ticket #92, AC4).

    - les valeurs passent ``ValeursProtocole`` (clés connues, contraintes du produit) ;
    - chaque provenance est dans l'énumération (litterature, test, personnel) ;
    - chaque valeur porte sa provenance, et aucune provenance n'est orpheline (PRODUCT.md,
      Temps 3 : « chaque valeur affiche sa provenance »).

    Lève ``ValueError`` avec un message clair en français ; n'écrit rien.
    """
    valeurs_validees = ValeursProtocole.model_validate(valeurs)

    provenance_validee: dict[str, Provenance] = {}
    for cle, valeur in provenance.items():
        try:
            provenance_validee[cle] = Provenance(valeur)
        except ValueError:
            raise ValueError(
                f"Provenance invalide pour « {cle} » : « {valeur} » "
                "(attendu : litterature, test ou personnel)."
            ) from None

    cles_valeurs = set(valeurs_validees.model_dump(exclude_none=True))
    cles_provenance = set(provenance_validee)
    manquantes = cles_valeurs - cles_provenance
    if manquantes:
        raise ValueError(
            f"Provenance manquante pour : {', '.join(sorted(manquantes))}. "
            "Chaque valeur du protocole porte sa provenance (litterature, test ou personnel)."
        )
    orphelines = cles_provenance - cles_valeurs
    if orphelines:
        raise ValueError(
            f"Provenance sans valeur correspondante : {', '.join(sorted(orphelines))}."
        )
    return valeurs_validees, provenance_validee
