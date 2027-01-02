"""Champs JSON libres derrière des schémas validés (Lot 1a, ticket #92, AC4).

Seams testés :
- ``db.contrats.regles`` — schéma validé de ``CycleModule.regles_progression`` par famille ;
- ``db.contrats.protocole`` — schéma validé de ``Protocole.valeurs`` + provenance ;
- ``db.accessors.protocole.enregistrer_protocole`` — l'écriture ne passe que par le schéma ;
- ``db.seed.seed`` — le seed écrit des règles qui passent le contrat.

Critères du ticket #92 : AC2 (payloads invalides rejetés avec erreur claire), AC4 (les champs
JSON existants ne sont lus/écrits que via des schémas validés — jamais réinterprétés différemment
par chaque écran). Les règles encodées sont celles de ``docs/PRODUCT.md`` et du seed, telles
quelles.
"""

from datetime import date
from typing import Any

import pytest
from db import metadata
from db.accessors.protocole import enregistrer_protocole, lire_protocole
from db.contrats.protocole import ValeursProtocole, valider_version_protocole
from db.contrats.regles import (
    ReglesAerobie,
    ReglesForceMax,
    ReglesProgression,
    ReglesPuissance,
    ReglesResi,
    valider_regles_progression,
)
from db.models.cycle_module import CycleModule
from db.models.protocole import Protocole
from db.seed import REGLES_RESI, seed
from pydantic import TypeAdapter, ValidationError
from sqlalchemy import create_engine
from sqlmodel import Session, select

adapter_regles = TypeAdapter(ReglesProgression)


@pytest.fixture
def session() -> Session:
    engine = create_engine("sqlite://")
    metadata.create_all(engine)
    with Session(engine) as session:
        yield session


def _erreurs(erreur: ValidationError) -> str:
    return " | ".join(f"{e['loc']}: {e['msg']}" for e in erreur.errors())


# ------------------------------------------------------------------ regles_progression (AC4)


def _regles_resi_seed() -> dict[str, Any]:
    """La forme exacte que le seed écrit aujourd'hui, plus le discriminateur de famille."""
    return {"famille": "resi", **REGLES_RESI}


def test_les_regles_resi_du_seed_passent_le_contrat() -> None:
    """AC4 : les règles resi existantes (telles quelles) sont valides — aucune réinterprétation."""
    regles = valider_regles_progression(_regles_resi_seed())
    assert isinstance(regles, ReglesResi)
    assert regles.protocole == "4x4"
    assert regles.calibrage == "bleus, jamais les rouges"
    assert regles.recuperation == "48 h minimum entre deux séances"


def test_les_regles_sans_famille_sont_refusees() -> None:
    """AC4 : sans discriminateur, impossible de savoir quelle grille interprète le JSON."""
    with pytest.raises(ValidationError):
        valider_regles_progression(dict(REGLES_RESI))


def test_une_regle_deviant_du_protocole_est_refusee() -> None:
    """AC2/AC4 : « calibrage rouges » ou « récup 24 h » ne sont pas le protocole — rejet clair."""
    payload = _regles_resi_seed()
    payload["calibrage"] = "rouges, tant pis"
    with pytest.raises(ValidationError) as erreur:
        valider_regles_progression(payload)
    assert "calibrage" in _erreurs(erreur.value)

    payload = _regles_resi_seed()
    payload["recuperation"] = "24 h suffisent"
    with pytest.raises(ValidationError) as erreur:
        valider_regles_progression(payload)
    assert "recuperation" in _erreurs(erreur.value)


def test_une_cle_hors_contrat_dans_les_regles_est_refusee() -> None:
    payload = _regles_resi_seed()
    payload["rpe"] = "7 sur 10"
    with pytest.raises(ValidationError) as erreur:
        valider_regles_progression(payload)
    assert "rpe" in _erreurs(erreur.value)


def test_les_regles_des_3_autres_familles_sont_valides() -> None:
    """AC1/AC4 : chaque famille a son schéma de règles, repris de la table des grilles."""
    force_max = valider_regles_progression(
        {
            "famille": "force_max",
            "fraicheur": "Toujours frais",
            "progression": "progression conservatrice",
            "douleur": "douleur = arrêt, pas ajustement",
        }
    )
    assert isinstance(force_max, ReglesForceMax)

    puissance = valider_regles_progression(
        {
            "famille": "puissance",
            "stop": "Stop quand la qualité baisse, pas quand l'échec s'accumule",
            "fatigue": "jamais sous fatigue",
        }
    )
    assert isinstance(puissance, ReglesPuissance)

    aerobie = valider_regles_progression(
        {
            "famille": "aerobie",
            "regle_pompe": "Si la pompe dépasse la cible, niveau en dessous",
            "regle_duree": "calibrer pour tenir la durée cible",
        }
    )
    assert isinstance(aerobie, ReglesAerobie)
    assert (aerobie.pompe_cible_min, aerobie.pompe_cible_max) == (2, 4)  # cible 2-4/10 (défaut)


def test_les_regles_d_une_famille_refusent_les_regles_d_une_autre() -> None:
    """AC2 : une règle resi dans un payload force_max (ou l'inverse) est rejetée."""
    with pytest.raises(ValidationError):
        valider_regles_progression(
            {
                "famille": "force_max",
                "fraicheur": "Toujours frais",
                "progression": "progression conservatrice",
                "douleur": "douleur = arrêt, pas ajustement",
                "chute": "chute en série 1-2 → redescente immédiate du palier",
            }
        )


def test_la_cible_de_pompe_aerobie_doit_etre_coherente() -> None:
    """AC2 : cible 2-4/10 — un min au-dessus du max est une grille invalide."""
    with pytest.raises(ValidationError) as erreur:
        valider_regles_progression(
            {
                "famille": "aerobie",
                "pompe_cible_min": 5,
                "pompe_cible_max": 2,
                "regle_pompe": "Si la pompe dépasse la cible, niveau en dessous",
                "regle_duree": "calibrer pour tenir la durée cible",
            }
        )
    assert "cible" in _erreurs(erreur.value)


def test_une_cible_de_pompe_hors_0_10_est_refusee() -> None:
    with pytest.raises(ValidationError):
        valider_regles_progression(
            {
                "famille": "aerobie",
                "pompe_cible_max": 12,
                "regle_pompe": "Si la pompe dépasse la cible, niveau en dessous",
                "regle_duree": "calibrer pour tenir la durée cible",
            }
        )


# ---------------------------------------------------------------------- Protocole.valeurs (AC4)


def test_valeurs_protocole_avec_les_cles_du_produit_sont_valides() -> None:
    """AC4 : niveau de départ, objectif daté, calendrier hebdo, dominante, contraintes dures."""
    valeurs = ValeursProtocole.model_validate(
        {
            "palier_depart": "1",
            "objectif": "Passer 7a+ en bloc",
            "objectif_date": "2027-03-01",
            "dominante": "resi",
            "seances_par_semaine": 2,
            "recuperation_heures_min": 48,
            "calibrage": "bleus",
        }
    )
    assert valeurs.dominante == "resi"
    assert valeurs.objectif_date == date(2027, 3, 1)


def test_une_cle_inconnue_dans_les_valeurs_est_refusee() -> None:
    """AC4 : une nouvelle valeur de protocole s'ajoute au contrat, jamais en JSON libre."""
    with pytest.raises(ValidationError) as erreur:
        ValeursProtocole.model_validate({"palier_depart": "1", "rpe_cible": 7})
    assert "rpe_cible" in _erreurs(erreur.value)


@pytest.mark.parametrize(
    ("cle", "valeur"),
    [
        ("seances_par_semaine", 0),  # volume hebdo flexible : 1 à 3 séances (PRODUCT.md)
        ("seances_par_semaine", 4),
        ("recuperation_heures_min", 24),  # contrainte dure : 48 h minimum (GLOSSARY)
        ("dominante", "technique"),  # hors des 4 familles physiques du contrat
        ("calibrage", "rouges"),  # calibrage bleus, jamais les rouges
        ("objectif_date", "pas-une-date"),
    ],
)
def test_des_valeurs_hors_regles_sont_refusees(cle: str, valeur: Any) -> None:
    """AC2/AC3 : les contraintes du produit sont encodées dans le schéma, pas dans chaque écran."""
    with pytest.raises(ValidationError) as erreur:
        ValeursProtocole.model_validate({cle: valeur})
    assert cle in _erreurs(erreur.value)


def test_les_grilles_personnalisees_sont_validees_par_famille() -> None:
    """AC4 : « valeurs personnalisées des grilles » = des règles validées, pas du JSON libre."""
    valeurs = ValeursProtocole.model_validate(
        {
            "palier_depart": "1",
            "grilles": [
                _regles_resi_seed(),
                {
                    "famille": "aerobie",
                    "regle_pompe": "Si la pompe dépasse la cible, niveau en dessous",
                    "regle_duree": "calibrer pour tenir la durée cible",
                },
            ],
        }
    )
    assert valeurs.grilles is not None
    assert isinstance(valeurs.grilles[0], ReglesResi)
    assert isinstance(valeurs.grilles[1], ReglesAerobie)

    with pytest.raises(ValidationError):
        ValeursProtocole.model_validate(
            {"grilles": [{"famille": "resi", "protocole": "5x5"}]}  # pas le protocole 4x4
        )


# ------------------------------------------------------- couple valeurs + provenance (AC4)


def test_chaque_valeur_porte_sa_provenance() -> None:
    """AC4 : PRODUCT.md Temps 3 — chaque valeur affiche sa provenance."""
    valeurs, provenance = valider_version_protocole(
        {"palier_depart": "1", "objectif": "7a+"},
        {"palier_depart": "test", "objectif": "personnel"},
    )
    assert valeurs.palier_depart == "1"
    assert provenance == {"palier_depart": "test", "objectif": "personnel"}


def test_une_valeur_sans_provenance_est_refusee_avec_erreur_claire() -> None:
    with pytest.raises(ValueError, match="[Pp]rovenance manquante"):
        valider_version_protocole(
            {"palier_depart": "1", "objectif": "7a+"}, {"palier_depart": "test"}
        )


def test_une_provenance_orpheline_est_refusee_avec_erreur_claire() -> None:
    with pytest.raises(ValueError, match="[Pp]rovenance sans valeur"):
        valider_version_protocole({"palier_depart": "1"}, {"palier_depart": "test", "xyz": "test"})


def test_une_provenance_hors_enum_est_refusee_avec_erreur_claire() -> None:
    with pytest.raises(ValueError, match="[Pp]rovenance invalide"):
        valider_version_protocole({"palier_depart": "1"}, {"palier_depart": "coach"})


# ------------------------------------------------------- écriture via l'accessor (AC4)


def test_l_accessor_ecrit_une_version_normalisee_par_le_schema(session: Session) -> None:
    """AC4 : ce qui est écrit en base est la forme normalisée du schéma (enum → valeur JSON)."""
    protocole = enregistrer_protocole(
        session,
        valeurs={"palier_depart": "1", "dominante": "resi", "objectif_date": "2027-03-01"},
        provenance={"palier_depart": "test", "dominante": "personnel", "objectif_date": "test"},
    )
    relu = lire_protocole(session)
    assert relu is not None
    assert relu.valeurs == {
        "palier_depart": "1",
        "dominante": "resi",
        "objectif_date": "2027-03-01",
    }
    assert relu.provenance["dominante"] == "personnel"
    # Le stocké repasse le contrat de lecture.
    ValeursProtocole.model_validate(relu.valeurs)
    assert protocole.version == 1


def test_l_accessor_refuse_une_valeur_hors_contrat(session: Session) -> None:
    """AC4 : aucune écriture en JSON libre — le refus porte un message clair."""
    with pytest.raises(ValueError, match="rpe_cible"):
        enregistrer_protocole(
            session,
            valeurs={"rpe_cible": 7},
            provenance={"rpe_cible": "test"},
        )
    assert session.exec(select(Protocole)).all() == []


def test_l_accessor_refuse_une_valeur_sans_provenance(session: Session) -> None:
    with pytest.raises(ValueError, match="[Pp]rovenance manquante"):
        enregistrer_protocole(session, valeurs={"palier_depart": "1"}, provenance={})
    assert session.exec(select(Protocole)).all() == []


# ------------------------------------------------------------------- seed via le schéma (AC4)


def test_le_seed_ecrit_des_regles_qui_passent_le_contrat(session: Session) -> None:
    """AC4 : le seed écrit ``regles_progression`` via le schéma validé (famille incluse)."""
    seed(session)
    module = session.exec(select(CycleModule).where(CycleModule.nom == "resi")).one()
    regles = valider_regles_progression(module.regles_progression)  # la lecture passe le contrat
    assert isinstance(regles, ReglesResi)
    assert module.regles_progression["famille"] == "resi"
    # Les valeurs du protocole sont inchangées (encodées telles quelles).
    assert module.regles_progression["protocole"] == "4x4"
    assert module.regles_progression["calibrage"] == "bleus, jamais les rouges"
    assert "complet" in module.regles_progression["paliers"]
