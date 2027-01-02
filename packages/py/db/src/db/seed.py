"""Seed du domaine CroixCap : l'état de départ de l'app (données stables, saisies une fois).

``seed`` est idempotent : une base qui contient déjà un ``Profile`` est laissée telle quelle.
Les séances, ticklist et synchro restent vides — ce sont des données variables, saisies au fil de l'eau.
"""

from datetime import date

from sqlmodel import Session, select

from .contrats.regles import valider_regles_progression
from .models.cycle_module import CycleModule
from .models.exercise_db import ExerciseDB
from .models.gym import Gym
from .models.plan_macro import PlanMacro
from .models.profile import Profile

RADAR_PAUL: dict[str, dict[str, int]] = {
    "Physique": {
        "endurance": 3,
        "force_maximale": 3,
        "puissance": 2,
        "recuperation": 3,
    },
    "Technique": {
        "prises": 3,
        "placement_pieds": 3,
        "lecture_voie": 2,
        "equilibre": 3,
        "mouvement": 3,
    },
    "Tactique": {"gestion_effort": 3, "choix_sequence": 2, "repos_entre_voies": 3},
    "Mental": {"concentration": 3, "gestion_du_stress": 2, "motivation": 4},
}

REGLES_RESI: dict[str, str] = {
    "protocole": "4x4",
    "paliers": "1 à complet",
    "calibrage": "bleus, jamais les rouges",
    "progression": "palier +1 si la séance est sans chute",
    "chute": "chute en série 1-2 → redescente immédiate du palier",
    "recuperation": "48 h minimum entre deux séances",
    "pompe": "notée 0-10, seuil d'alerte à 8/10 (repos allongé)",
    "adaptation": "une seule variable à la fois",
}

# k signés (cotations_sous_max) issus de docs/recherche-calibrage-cotations.md — confiance
# medium (transpositions), à valider avec le coach. Jamais de constante globale (ticket #37).
EXERCICES_PROTOCOLE_PERSO: list[dict[str, str | int]] = [
    {
        "nom": "Échauffement technique",
        "type": "echauffement",
        "domaine_radar": "Technique",
        "equipement": "",
        "difficulte": 1,
        "cotations_sous_max": -3,  # échauffement 3-4 cotations sous le max
    },
    {
        "nom": "4x4",
        "type": "resi",
        "domaine_radar": "Physique",
        "equipement": "mur d'escalade",
        "difficulte": 4,
        "cotations_sous_max": -2,  # reco N-2/N-3, exemple acté « N max − 2 »
    },
    {
        "nom": "Cycles pompe/récup",
        "type": "resi",
        "domaine_radar": "Physique",
        "equipement": "mur d'escalade",
        "difficulte": 4,
        "cotations_sous_max": -1,  # N-1 à N-2
    },
    {
        "nom": "Volume continu",
        "type": "volume",
        "domaine_radar": "Physique",
        "equipement": "mur d'escalade",
        "difficulte": 3,
        "cotations_sous_max": -3,  # N-3 à N-4
    },
    {
        "nom": "Poutre",
        "type": "force",
        "domaine_radar": "Physique",
        "equipement": "poutre",
        "difficulte": 3,
        "cotations_sous_max": 0,  # force max : N à N+1
    },
    {
        "nom": "Suspendus",
        "type": "force",
        "domaine_radar": "Physique",
        "equipement": "barre de traction",
        "difficulte": 4,
        "cotations_sous_max": 0,  # force max : N à N+1
    },
    {
        "nom": "Descente + étirements",
        "type": "recuperation",
        "domaine_radar": "Physique",
        "equipement": "",
        "difficulte": 1,
        "cotations_sous_max": 0,  # non coté
    },
    {
        "nom": "Lecture de voie",
        "type": "technique",
        "domaine_radar": "Technique",
        "equipement": "",
        "difficulte": 2,
        "cotations_sous_max": -4,  # drills : N-3 à N-5
    },
    {
        "nom": "Travail de placement des pieds",
        "type": "technique",
        "domaine_radar": "Technique",
        "equipement": "",
        "difficulte": 2,
        "cotations_sous_max": -4,  # drills : N-3 à N-5
    },
    {
        "nom": "Bloc limité sur Kilter",
        "type": "technique",
        "domaine_radar": "Technique",
        "equipement": "Kilter",
        "difficulte": 4,
        "cotations_sous_max": 1,  # boulder limite : N+1
    },
    {
        "nom": "Respiration et gestion du stress",
        "type": "mental",
        "domaine_radar": "Mental",
        "equipement": "",
        "difficulte": 2,
        "cotations_sous_max": -3,  # basse intensité
    },
]


def seed(session: Session) -> None:
    if session.exec(select(Profile)).first() is not None:
        return
    plan = PlanMacro(
        nom="Cycle resi nov.–déc. 2026",
        date_debut=date(2026, 11, 2),
        date_fin=date(2026, 12, 31),
        jalons=[
            {
                "type": "coach",
                "nom": "Lundi coach",
                "recurrence": "hebdomadaire",
                "jour": "lundi",
            },
            {"type": "sortie", "nom": "Sortie falaise", "lieu": "Annot"},
        ],
        objectifs=[
            "Terminer le cycle resi jusqu'au palier complet",
            "Passer 7a+ en bloc et en falaise",
        ],
    )
    session.add(plan)
    session.flush()
    session.add(
        Profile(
            nom="Paul Bouche",
            objectif_principal="Progresser en résistance (cycle 4x4) et passer 7a+ en bloc et falaise",
            objectifs_secondaires=[
                "Consigner chaque séance (CR < 30 s)",
                "Tenir le carnet de croix à jour",
            ],
            n_max="7a",
            n_a_vue="6c+",
            radar=RADAR_PAUL,
            plus="Bonne motivation, régularité des séances",
            moins="Gestion de la pompe en fin de cycle, peur en tête en falaise",
        )
    )
    session.add(
        Gym(
            nom="BlocParty",
            representation="couleur",  # bleus = référence du calibrage — docs/lieux-connus.md
            echelle="french",
            n_max=None,  # repli Profile.n_max (7a)
            etat_du_jour={
                "frequentation": "calme",
                "sections_fermees": [],
                "kilter_disponible": True,
            },
        )
    )
    session.add(
        CycleModule(
            nom="resi",
            description="Cycle de résistance 4x4, calibré sur les bleus",
            plan_macro_id=plan.id,
            # Lot 1a (ticket #92, AC4) : regles_progression n'est écrit qu'au travers du schéma
            # validé de sa famille — les valeurs du protocole restent celles ci-dessus, telles
            # quelles ; le discriminateur « famille » est ajouté par le contrat.
            regles_progression=valider_regles_progression(
                {"famille": "resi", **REGLES_RESI}
            ).model_dump(mode="json"),
            palier_actuel="1",
        )
    )
    for exercice in EXERCICES_PROTOCOLE_PERSO:
        session.add(ExerciseDB(source="protocole perso", **exercice))  # type: ignore[arg-type]
    session.commit()
