"""Contrats typés par famille physique — mesures et actions (Lot 1a, ticket #92).

Seam testé : ``db.contrats`` (commun, mesures, actions) — les schémas Pydantic qui valideront
les payloads à la frontière web↔API. Critères du ticket #92 :

- AC1 : chacune des 4 familles (resi, force max, puissance, aérobie/continuité) a un contrat
  typé pour ses mesures et ses actions (union discriminée).
- AC2 : les DTO rejettent les payloads invalides avec une erreur claire.
- AC3 : fatigue générale = 5 niveaux (Effort) ; pompe = 0-10 uniquement quand la grille de la
  famille la demande (resi et aérobie oui, force max et puissance non).

Sources de vérité : docs/PRODUCT.md (table des grilles, décisions figées du 10 déc. 2026) et
GLOSSARY.md (pompe 0-10, seuil 8/10, récup 48 h, effort 5 niveaux). Les règles y sont encodées
telles quelles, sans réinterprétation.
"""

from typing import Any

import pytest
from db.contrats.actions import (
    ACTIONS_PAR_FAMILLE,
    ActionAdaptation,
    ActionArretDouleur,
    ActionFinSeanceQualite,
    ActionNiveauEnDessous,
    ActionRedescentePalier,
    ActionReposAllonge,
)
from db.contrats.commun import (
    POMPE_MAX,
    POMPE_MIN,
    RECUPERATION_MIN_HEURES,
    SEUIL_POMPE_ALERTE,
    Effort,
    Famille,
    Pompe,
    Provenance,
)
from db.contrats.mesures import (
    MesuresAerobie,
    MesuresFamille,
    MesuresForceMax,
    MesuresPuissance,
    MesuresResi,
)
from pydantic import TypeAdapter, ValidationError

adapter_mesures = TypeAdapter(MesuresFamille)
adapter_actions = TypeAdapter(ActionAdaptation)


def _erreurs(erreur: ValidationError) -> str:
    """Toutes les erreurs d'une ValidationError, en une chaîne (pour les assertions de clarté)."""
    return " | ".join(f"{e['loc']}: {e['msg']}" for e in erreur.errors())


# --------------------------------------------------------------------------- commun (AC3)


def test_effort_a_exactement_5_niveaux() -> None:
    """AC3 : fatigue générale = 5 niveaux (léger, modéré, dur, très dur, max), jamais de RPE."""
    assert [e.value for e in Effort] == ["leger", "modere", "dur", "tres_dur", "max"]


@pytest.mark.parametrize("valeur", ["leger", "modere", "dur", "tres_dur", "max"])
def test_effort_accepte_les_5_niveaux(valeur: str) -> None:
    assert TypeAdapter(Effort).validate_python(valeur) is Effort(valeur)


@pytest.mark.parametrize("valeur", ["extreme", "epuise", "", "LEGER", 3, 7, None])
def test_effort_rejette_tout_ce_qui_n_est_pas_un_des_5_niveaux(valeur: Any) -> None:
    """AC3 : pas de 6e niveau, pas de RPE chiffré (entier), pas de libellé libre."""
    with pytest.raises(ValidationError):
        TypeAdapter(Effort).validate_python(valeur)


def test_pompe_est_un_entier_entre_0_et_10() -> None:
    """AC3 : pompe = 0-10 (GLOSSARY)."""
    adapter = TypeAdapter(Pompe)
    assert adapter.validate_python(0) == POMPE_MIN
    assert adapter.validate_python(10) == POMPE_MAX
    for invalide in (-1, 11, 7.5, "8", None):
        with pytest.raises(ValidationError):
            adapter.validate_python(invalide)


def test_les_constantes_du_protocole_sont_celles_du_glossaire() -> None:
    """AC3 : seuil d'alerte pompe 8/10, récup 48 h minimum — encodés tels quels."""
    assert SEUIL_POMPE_ALERTE == 8
    assert RECUPERATION_MIN_HEURES == 48


def test_les_4_familles_physiques_sont_declarees() -> None:
    """AC1 : resi, force max, puissance, aérobie/continuité (docs/PRODUCT.md, « Dominante »)."""
    assert [f.value for f in Famille] == ["resi", "force_max", "puissance", "aerobie"]


def test_provenance_accepte_les_3_sources_du_produit() -> None:
    """PRODUCT.md Temps 3 : défaut de littérature, résultat de test, ou choix personnel."""
    assert [p.value for p in Provenance] == ["litterature", "test", "personnel"]
    with pytest.raises(ValidationError):
        TypeAdapter(Provenance).validate_python("coach")


# --------------------------------------------------------------------------- mesures resi (AC1, AC3)


def _mesures_resi_valides() -> dict[str, Any]:
    return {
        "famille": "resi",
        "chutes_par_serie": [0, 1, 0, 0],
        "pompe_par_serie": [3, 5, 8, 6],
        "repos_reels_minutes": 3,
        "effort_par_serie": ["modere", "dur", "dur", "tres_dur"],
    }


def test_mesures_resi_valides_sont_acceptees() -> None:
    """AC1 : la grille resi (référence) mesure pompe, chutes, repos réels, effort par série."""
    mesures = adapter_mesures.validate_python(_mesures_resi_valides())
    assert isinstance(mesures, MesuresResi)
    assert mesures.famille == "resi"
    assert mesures.pompe_par_serie == [3, 5, 8, 6]
    assert mesures.effort_par_serie[0] is Effort.MODERE


def test_mesures_resi_sans_pompe_sont_refusees() -> None:
    """AC3 : la grille resi DEMANDE la pompe au départ de chaque série — champ requis."""
    payload = _mesures_resi_valides()
    del payload["pompe_par_serie"]
    with pytest.raises(ValidationError) as erreur:
        adapter_mesures.validate_python(payload)
    assert "pompe_par_serie" in _erreurs(erreur.value)


@pytest.mark.parametrize("pompe", [-1, 11])
def test_mesures_resi_refusent_une_pompe_hors_0_10(pompe: int) -> None:
    """AC2/AC3 : pompe hors 0-10 → erreur claire pointant le champ."""
    payload = _mesures_resi_valides()
    payload["pompe_par_serie"] = [3, pompe, 8, 6]
    with pytest.raises(ValidationError) as erreur:
        adapter_mesures.validate_python(payload)
    assert "pompe_par_serie" in _erreurs(erreur.value)


def test_mesures_resi_refusent_des_longueurs_incoherentes_entre_series() -> None:
    """AC2 : une entrée par série pour chutes/pompe/effort — jamais réinterprété par écran."""
    payload = _mesures_resi_valides()
    payload["effort_par_serie"] = ["dur", "dur"]
    with pytest.raises(ValidationError) as erreur:
        adapter_mesures.validate_python(payload)
    assert "même longueur" in _erreurs(erreur.value)


def test_mesures_resi_refusent_un_effort_hors_5_niveaux() -> None:
    """AC3 : effort par série = 5 niveaux, pas de RPE chiffré."""
    payload = _mesures_resi_valides()
    payload["effort_par_serie"] = ["modere", "dur", "dur", 9]
    with pytest.raises(ValidationError) as erreur:
        adapter_mesures.validate_python(payload)
    assert "effort_par_serie" in _erreurs(erreur.value)


def test_mesures_resi_refusent_les_chutes_negatives_et_les_champs_inconnus() -> None:
    """AC2 : chutes >= 0 ; tout champ hors contrat est rejeté (extra forbid)."""
    payload = _mesures_resi_valides()
    payload["chutes_par_serie"] = [0, -1, 0, 0]
    with pytest.raises(ValidationError):
        adapter_mesures.validate_python(payload)

    payload = _mesures_resi_valides()
    payload["rpe"] = 7
    with pytest.raises(ValidationError) as erreur:
        adapter_mesures.validate_python(payload)
    assert "rpe" in _erreurs(erreur.value)


# --------------------------------------------------------------------- mesures force max (AC1, AC3)


def test_mesures_force_max_valides_avec_charge_ajoutee_ou_pct_poids_de_corps() -> None:
    """AC1 : charge ajoutée OU % du poids de corps, durée de suspension par essai, effort à froid."""
    pour_kg = adapter_mesures.validate_python(
        {
            "famille": "force_max",
            "charge_ajoutee_kg": 5.0,
            "duree_suspension_secondes": [7, 5, 3],
            "effort_par_serie": ["dur", "dur", "tres_dur"],
        }
    )
    assert isinstance(pour_kg, MesuresForceMax)

    pour_pct = adapter_mesures.validate_python(
        {
            "famille": "force_max",
            "charge_pct_poids_corps": 110,
            "duree_suspension_secondes": [7],
            "effort_par_serie": ["dur"],
        }
    )
    assert isinstance(pour_pct, MesuresForceMax)
    assert pour_pct.charge_pct_poids_corps == 110


def test_mesures_force_max_sans_aucune_charge_sont_refusees() -> None:
    """AC2 : « charge ajoutée ou % du poids de corps » — l'une des deux au moins."""
    with pytest.raises(ValidationError) as erreur:
        adapter_mesures.validate_python(
            {
                "famille": "force_max",
                "duree_suspension_secondes": [7],
                "effort_par_serie": ["dur"],
            }
        )
    assert "charge" in _erreurs(erreur.value)


def test_mesures_force_max_refusent_la_pompe() -> None:
    """AC3 : la grille force max ne demande PAS la pompe — la fournir est une erreur, pas un oubli."""
    with pytest.raises(ValidationError) as erreur:
        adapter_mesures.validate_python(
            {
                "famille": "force_max",
                "charge_ajoutee_kg": 5.0,
                "duree_suspension_secondes": [7],
                "effort_par_serie": ["dur"],
                "pompe_par_serie": [5],
            }
        )
    assert "pompe_par_serie" in _erreurs(erreur.value)


def test_mesures_force_max_refusent_une_duree_nulle() -> None:
    with pytest.raises(ValidationError):
        adapter_mesures.validate_python(
            {
                "famille": "force_max",
                "charge_ajoutee_kg": 5.0,
                "duree_suspension_secondes": [0],
                "effort_par_serie": ["dur"],
            }
        )


# ---------------------------------------------------------------------- mesures puissance (AC1, AC3)


def test_mesures_puissance_valides() -> None:
    """AC1 : réussite/échec par répétition, qualité de contact, effort saisi à froid."""
    mesures = adapter_mesures.validate_python(
        {
            "famille": "puissance",
            "repetitions": [
                {"reussite": True, "qualite_contact": "contact net"},
                {"reussite": False},
            ],
            "effort": "dur",
        }
    )
    assert isinstance(mesures, MesuresPuissance)
    assert mesures.repetitions[0].reussite is True
    assert mesures.effort is Effort.DUR


def test_mesures_puissance_refusent_la_pompe() -> None:
    """AC3 : la grille puissance ne demande PAS la pompe (jamais sous fatigue, saisi à froid)."""
    with pytest.raises(ValidationError) as erreur:
        adapter_mesures.validate_python(
            {
                "famille": "puissance",
                "repetitions": [{"reussite": True}],
                "effort": "dur",
                "pompe": 4,
            }
        )
    assert "pompe" in _erreurs(erreur.value)


def test_mesures_puissance_refusent_un_volume_vide() -> None:
    with pytest.raises(ValidationError):
        adapter_mesures.validate_python(
            {"famille": "puissance", "repetitions": [], "effort": "dur"}
        )


# ----------------------------------------------------------------------- mesures aérobie (AC1, AC3)


def test_mesures_aerobie_valides() -> None:
    """AC1 : durée de grimpe continue, pompe relevée début/milieu/fin, récupérations."""
    mesures = adapter_mesures.validate_python(
        {
            "famille": "aerobie",
            "duree_grimpe_continue_minutes": 25,
            "pompe_relevee": [2, 3, 4],
            "recuperations_minutes": [2, 3],
        }
    )
    assert isinstance(mesures, MesuresAerobie)
    assert mesures.pompe_relevee == [2, 3, 4]


def test_mesures_aerobie_refusent_plus_de_trois_releves_de_pompe() -> None:
    """AC2 : la grille relève la pompe début/milieu/fin — 3 relevés maximum, pas un de plus."""
    with pytest.raises(ValidationError) as erreur:
        adapter_mesures.validate_python(
            {
                "famille": "aerobie",
                "duree_grimpe_continue_minutes": 25,
                "pompe_relevee": [2, 3, 4, 5],
            }
        )
    assert "pompe_relevee" in _erreurs(erreur.value)


def test_mesures_aerobie_refusent_une_pompe_hors_0_10_et_une_duree_nulle() -> None:
    with pytest.raises(ValidationError):
        adapter_mesures.validate_python(
            {
                "famille": "aerobie",
                "duree_grimpe_continue_minutes": 25,
                "pompe_relevee": [2, 11],
            }
        )
    with pytest.raises(ValidationError):
        adapter_mesures.validate_python(
            {"famille": "aerobie", "duree_grimpe_continue_minutes": 0, "pompe_relevee": [2]}
        )


# --------------------------------------------------------------------------- union discriminée (AC1)


def test_l_union_rejette_une_famille_inconnue_avec_erreur_claire() -> None:
    """AC2 : « technique » n'est pas une famille physique du contrat (hors périmètre Lot 1a)."""
    with pytest.raises(ValidationError) as erreur:
        adapter_mesures.validate_python({"famille": "technique"})
    message = _erreurs(erreur.value)
    assert "technique" in message
    assert "resi" in message  # les tags attendus sont listés dans l'erreur


def test_l_union_rejette_un_payload_sans_famille() -> None:
    with pytest.raises(ValidationError):
        adapter_mesures.validate_python({"chutes_par_serie": [0]})


def test_chaque_famille_a_son_propre_contrat_de_mesures() -> None:
    """AC1 : les 4 familles sont toutes couvertes par l'union, chacune avec ses mesures."""
    for famille, payload in [
        ("resi", _mesures_resi_valides()),
        (
            "force_max",
            {
                "famille": "force_max",
                "charge_ajoutee_kg": 2.5,
                "duree_suspension_secondes": [7],
                "effort_par_serie": ["dur"],
            },
        ),
        (
            "puissance",
            {"famille": "puissance", "repetitions": [{"reussite": True}], "effort": "modere"},
        ),
        (
            "aerobie",
            {
                "famille": "aerobie",
                "duree_grimpe_continue_minutes": 20,
                "pompe_relevee": [3],
            },
        ),
    ]:
        mesures = adapter_mesures.validate_python(payload)
        assert mesures.famille == famille


# --------------------------------------------------------------------------- actions (AC1, AC2, AC3)


def test_chaque_famille_a_au_moins_une_action_d_adaptation() -> None:
    """AC1 : les actions d'adaptation de chaque famille sont celles de sa grille (PRODUCT.md)."""
    assert set(ACTIONS_PAR_FAMILLE) == {"resi", "force_max", "puissance", "aerobie"}
    assert all(types for types in ACTIONS_PAR_FAMILLE.values())


def test_action_resi_redescente_palier_encode_la_regle_telle_quelle() -> None:
    """AC1 : chute en série 1-2 = un cran vers le bas, sans négocier ; variable unique « palier »."""
    action = adapter_actions.validate_python(
        {"famille": "resi", "type": "redescente_palier", "serie_chute": 2}
    )
    assert isinstance(action, ActionRedescentePalier)
    assert action.variable == "palier"
    assert action.crans == 1


@pytest.mark.parametrize("serie", [0, 3, 4])
def test_action_redescente_palier_hors_series_1_2_est_refusee(serie: int) -> None:
    """AC2 : la règle ne vise que les séries 1-2 — une chute en série 3 n'y ouvre pas droit."""
    with pytest.raises(ValidationError) as erreur:
        adapter_actions.validate_python(
            {"famille": "resi", "type": "redescente_palier", "serie_chute": serie}
        )
    assert "serie_chute" in _erreurs(erreur.value)


@pytest.mark.parametrize("pompe", [8, 9, 10])
def test_action_resi_repos_allonge_des_que_la_pompe_atteint_8(pompe: int) -> None:
    """AC3 : pompe >= 8/10 = repos allongé (GLOSSARY) ; variable unique « repos »."""
    action = adapter_actions.validate_python(
        {"famille": "resi", "type": "repos_allonge", "pompe": pompe}
    )
    assert isinstance(action, ActionReposAllonge)
    assert action.variable == "repos"


def test_action_resi_repos_allonge_sous_le_seuil_est_refusee() -> None:
    """AC2 : en dessous de 8/10, l'action « repos allongé » ne s'applique pas."""
    with pytest.raises(ValidationError) as erreur:
        adapter_actions.validate_python({"famille": "resi", "type": "repos_allonge", "pompe": 7})
    assert "pompe" in _erreurs(erreur.value)


def test_action_aerobie_niveau_en_dessous_quand_la_pompe_depasse_la_cible() -> None:
    """AC1 : « si la pompe dépasse la cible, niveau en dessous » (PRODUCT.md)."""
    action = adapter_actions.validate_python(
        {"famille": "aerobie", "type": "niveau_en_dessous", "pompe_relevee": 5, "pompe_cible_max": 4}
    )
    assert isinstance(action, ActionNiveauEnDessous)
    assert action.variable == "niveau"


@pytest.mark.parametrize("pompe", [3, 4])
def test_action_aerobie_niveau_en_dessous_sans_depassement_est_refusee(pompe: int) -> None:
    """AC2 : à la cible ou en dessous, pas de descente de niveau."""
    with pytest.raises(ValidationError) as erreur:
        adapter_actions.validate_python(
            {"famille": "aerobie", "type": "niveau_en_dessous", "pompe_relevee": pompe}
        )
    assert "cible" in _erreurs(erreur.value)


def test_action_force_max_arret_douleur_pas_ajustement() -> None:
    """AC1 : « douleur = arrêt, pas ajustement » (PRODUCT.md, force maximale)."""
    action = adapter_actions.validate_python(
        {"famille": "force_max", "type": "arret_douleur", "motif": "douleur_tendineuse"}
    )
    assert isinstance(action, ActionArretDouleur)
    assert action.variable == "arret"


def test_action_puissance_fin_seance_quand_la_qualite_baixse() -> None:
    """AC1 : « stop quand la qualité baisse, pas quand l'échec s'accumule » (PRODUCT.md)."""
    action = adapter_actions.validate_python(
        {"famille": "puissance", "type": "fin_seance_qualite", "motif": "qualite_degradee"}
    )
    assert isinstance(action, ActionFinSeanceQualite)
    assert action.variable == "arret"


def test_l_union_des_actions_rejette_un_type_inconnu_ou_incoherent() -> None:
    """AC2 : un type hors contrat, ou une famille incohérente avec le type, est rejeté."""
    with pytest.raises(ValidationError):
        adapter_actions.validate_python({"famille": "resi", "type": "action_inconnue"})
    with pytest.raises(ValidationError):
        # « niveau_en_dessous » est une action de la famille aérobie, pas resi.
        adapter_actions.validate_python(
            {"famille": "resi", "type": "niveau_en_dessous", "pompe_relevee": 9}
        )


def test_une_action_ne_change_qu_une_seule_variable() -> None:
    """AC1 : « une seule variable à la fois » est structurel — chaque action déclare SA variable."""
    for payload in [
        {"famille": "resi", "type": "redescente_palier", "serie_chute": 1},
        {"famille": "resi", "type": "repos_allonge", "pompe": 8},
        {"famille": "aerobie", "type": "niveau_en_dessous", "pompe_relevee": 6},
        {"famille": "force_max", "type": "arret_douleur", "motif": "douleur_tendineuse"},
        {"famille": "puissance", "type": "fin_seance_qualite", "motif": "qualite_degradee"},
    ]:
        action = adapter_actions.validate_python(payload)
        assert isinstance(action.variable, str) and action.variable != ""
        # Tout champ supplémentaire (une 2e variable) est rejeté par le contrat.
        with pytest.raises(ValidationError):
            adapter_actions.validate_python({**payload, "autre_variable": "volume"})
