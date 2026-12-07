"""Workflow ``adapt_session`` : blocage déclaré en direct à la salle → 2-3 adaptations proposées,
conformes aux règles du cycle, une seule variable change à la fois ; le choix est enregistré dans
la ``Seance`` (champs ``blocages`` + ``adaptation_choisie``).

Schéma : ``blocage ──> règles du cycle ──> substitutions possibles (1 variable max)``. Les règles
du protocole sont encodées telles quelles : substitution par un bloc de même domaine radar, volume
réduit même structure en cas de fatigue, pompe >= 8/10 = repos allongé, calibrage sur les bleus
jamais les rouges. Les blocages canoniques : Kilter indisponible, foule, section fermée, fatigue,
météo. Les chips proposées sont contextuelles à la salle (équipement déclaré dans ``Gym``).
"""

from dataclasses import dataclass
from typing import Any

from sqlmodel import Session, select

from ..models.exercise_db import ExerciseDB
from ..models.gym import Gym
from ..models.seance import Seance
from .propose_session import (
    BLOC_KILTER,
    DESCENTE_ETIREMENTS,
    ECHAUFFEMENT,
    QUATRE_X_QUATRE,
    SEUIL_POMPE_ALERTE,
    VOLUME_CONTINU,
    blocages_suggeres,
)

KILTER_INDISPONIBLE = "kilter_indisponible"
FOULE = "foule"
SECTION_FERMEE = "section_fermee"
FATIGUE = "fatigue"
METEO = "meteo"
BLOCAGES_CANONIQUES = (KILTER_INDISPONIBLE, FOULE, SECTION_FERMEE, FATIGUE, METEO)

# Mots-clés du texte libre du chat → blocage canonique.
_MOTS_CLES = [
    (KILTER_INDISPONIBLE, ["kilter"]),
    (FOULE, ["foule", "plein", "monde"]),
    (SECTION_FERMEE, ["ferm"]),
    (FATIGUE, ["fatigue", "claqué", "crevé", "pompe"]),
    (METEO, ["météo", "meteo", "pluie", "pleut", "orage"]),
]

CYCLES_POMPE_RECUP = "Cycles pompe/récup"
LECTURE_DE_VOIE = "Lecture de voie"
PLACEMENT_DES_PIEDS = "Travail de placement des pieds"


@dataclass(frozen=True)
class OptionAdaptation:
    """Une adaptation proposée : une seule variable change par rapport à la séance du jour."""

    titre: str
    description: str
    variable: str
    exercices: list[str]


@dataclass(frozen=True)
class PropositionAdaptation:
    """Ce que le workflow produit : le blocage enregistré + les 2-3 adaptations proposées."""

    seance_id: int
    gym_nom: str
    blocage: str
    blocages_suggeres: list[str]
    adaptations: list[OptionAdaptation]


def blocage_canonique(texte_libre: str) -> str:
    """Interprète un texte libre du chat en blocage canonique."""
    texte = texte_libre.lower()
    for blocage, mots_cles in _MOTS_CLES:
        if any(mot in texte for mot in mots_cles):
            return blocage
    raise ValueError(f"Blocage non reconnu : « {texte_libre} ».")


def _structure_de_base(gym: Gym) -> list[str]:
    base = [ECHAUFFEMENT, QUATRE_X_QUATRE]
    if gym.etat_du_jour.get("kilter_disponible"):
        base.append(BLOC_KILTER)
    base.append(DESCENTE_ETIREMENTS)
    return base


def _remplacer(base: list[str], ancien: str, nouveau: str | None) -> list[str]:
    return [nouveau if ex == ancien else ex for ex in base if nouveau is not None or ex != ancien]


def _adaptations(
    session: Session, gym: Gym, blocage: str, niveau_fatigue: int | None
) -> list[OptionAdaptation]:
    """2-3 adaptations conformes aux règles du cycle ; chaque option ne change qu'une variable."""
    base = _structure_de_base(gym)
    if blocage == KILTER_INDISPONIBLE:
        domaine_kilter = session.exec(
            select(ExerciseDB).where(ExerciseDB.nom == BLOC_KILTER)
        ).one().domaine_radar
        # Substituts de même domaine radar, sans Kilter (exercices Technique du seed).
        substituts = session.exec(
            select(ExerciseDB).where(
                ExerciseDB.domaine_radar == domaine_kilter, ExerciseDB.nom != BLOC_KILTER
            )
        ).all()
        options = [
            OptionAdaptation(
                titre=f"Bloc Kilter → {substitut.nom}",
                description=f"Le Kilter est indisponible : le bloc est remplacé par « {substitut.nom} », même domaine ({domaine_kilter}), sans équipement requis.",
                variable=f"bloc Kilter remplacé par « {substitut.nom} »",
                exercices=_remplacer(base, BLOC_KILTER, substitut.nom),
            )
            for substitut in substituts[:2]
        ]
        options.append(
            OptionAdaptation(
                titre="Séance sans Kilter",
                description="Le Kilter est indisponible : le bloc Kilter est retiré, le reste de la séance est inchangé.",
                variable="bloc Kilter retiré",
                exercices=_remplacer(base, BLOC_KILTER, None),
            )
        )
        return options
    if blocage == FATIGUE:
        niveau = niveau_fatigue if niveau_fatigue is not None else 7
        options = [
            OptionAdaptation(
                titre="4x4 → 3x4 (volume réduit)",
                description=f"Fatigue {niveau}/10 : 3 séries de 4 voies au lieu de 4, même structure (échauffement + séries + descente), calibrage sur les bleus (jamais les rouges).",
                variable="nombre de séries 4 → 3",
                exercices=base,
            ),
            OptionAdaptation(
                titre="4x4 → 2x4 (volume réduit)",
                description=f"Fatigue {niveau}/10 : 2 séries de 4 voies au lieu de 4, même structure, calibrage sur les bleus (jamais les rouges).",
                variable="nombre de séries 4 → 2",
                exercices=base,
            ),
        ]
        if niveau >= SEUIL_POMPE_ALERTE:
            # Règle du protocole : pompe >= 8/10 = repos allongé.
            options.append(
                OptionAdaptation(
                    titre="Repos allongé entre les séries",
                    description=f"Pompe à {niveau}/10 (seuil d'alerte 8/10) : repos allongé entre chaque série, volume inchangé.",
                    variable="repos entre les séries allongé",
                    exercices=base,
                )
            )
        else:
            options.append(
                OptionAdaptation(
                    titre="Volume continu (volume réduit)",
                    description=f"Fatigue {niveau}/10 : le 4x4 est remplacé par du volume continu, calibrage sur les bleus (jamais les rouges).",
                    variable="bloc principal 4x4 remplacé par volume continu",
                    exercices=_remplacer(base, QUATRE_X_QUATRE, VOLUME_CONTINU),
                )
            )
        return options
    if blocage in (FOULE, SECTION_FERMEE):
        raison = (
            "salle pleine" if blocage == FOULE else "section fermée"
        )
        return [
            OptionAdaptation(
                titre="Volume continu",
                description=f"{raison.capitalize()} : le 4x4 est remplacé par du volume continu, calibrage sur les bleus (jamais les rouges).",
                variable="bloc principal 4x4 remplacé par volume continu",
                exercices=_remplacer(base, QUATRE_X_QUATRE, VOLUME_CONTINU),
            ),
            OptionAdaptation(
                titre="Cycles pompe/récup",
                description=f"{raison.capitalize()} : le 4x4 est remplacé par des cycles pompe/récup sur les bleus (jamais les rouges).",
                variable="bloc principal 4x4 remplacé par cycles pompe/récup",
                exercices=_remplacer(base, QUATRE_X_QUATRE, CYCLES_POMPE_RECUP),
            ),
            OptionAdaptation(
                titre="Séance raccourcie",
                description=f"{raison.capitalize()} : seul le bloc principal est retiré, échauffement et descente sont conservés.",
                variable="bloc principal retiré",
                exercices=_remplacer(base, QUATRE_X_QUATRE, None),
            ),
        ]
    # METEO : falaise impraticable.
    return [
        OptionAdaptation(
            titre="Séance déplacée en salle couverte",
            description="Météo défavorable en falaise : la séance est déplacée en salle, contenu inchangé.",
            variable="lieu falaise → salle",
            exercices=base,
        ),
        OptionAdaptation(
            titre="Travail technique de repli",
            description="Météo défavorable : le bloc principal est remplacé par du travail de placement des pieds.",
            variable="bloc principal remplacé par travail technique",
            exercices=_remplacer(base, QUATRE_X_QUATRE, PLACEMENT_DES_PIEDS),
        ),
    ]


def _seance_du_jour(session: Session, seance_id: int) -> Seance:
    seance = session.get(Seance, seance_id)
    if seance is None or seance.statut not in ("proposee", "choisie"):
        raise ValueError(f"Séance {seance_id} inconnue ou non proposée.")
    return seance


def adapt_session(
    session: Session,
    *,
    seance_id: int,
    blocage: str | None = None,
    texte_libre: str | None = None,
    niveau_fatigue: int | None = None,
) -> PropositionAdaptation:
    """Enregistre le blocage dans la ``Seance`` et propose 2-3 adaptations (une seule variable
    change à la fois), calculées depuis l'état lu en base (séance du jour + salle)."""
    seance = _seance_du_jour(session, seance_id)
    if blocage is None:
        if texte_libre is None:
            raise ValueError("Indiquez un `blocage` canonique ou un `texte_libre`.")
        blocage = blocage_canonique(texte_libre)
    if blocage not in BLOCAGES_CANONIQUES:
        raise ValueError(f"Blocage inconnu : « {blocage} ».")
    if blocage not in seance.blocages:
        seance.blocages = [*seance.blocages, blocage]
        session.add(seance)
        session.commit()
    gym = session.get(Gym, seance.gym_id)
    return PropositionAdaptation(
        seance_id=seance.id,
        gym_nom=gym.nom,
        blocage=blocage,
        blocages_suggeres=blocages_suggeres(gym),
        adaptations=_adaptations(session, gym, blocage, niveau_fatigue),
    )


def choisir_adaptation(session: Session, seance_id: int, index: int) -> Seance:
    """Enregistre le choix de Paul dans la ``Seance`` (``adaptation_choisie``)."""
    seance = _seance_du_jour(session, seance_id)
    if not seance.blocages:
        raise ValueError(f"Séance {seance_id} sans blocage déclaré — appelez `adapt_session` d'abord.")
    gym = session.get(Gym, seance.gym_id)
    # shortcut: les adaptations sont recalculées depuis le dernier blocage déclaré, la fatigue
    # n'étant pas persistée — le choix porte sur l'index de la proposition affichée.
    adaptations = _adaptations(session, gym, seance.blocages[-1], None)
    if not 0 <= index < len(adaptations):
        raise ValueError(f"Index d'adaptation {index} hors de 0..{len(adaptations) - 1}.")
    seance.adaptation_choisie = adaptations[index].titre
    session.add(seance)
    session.commit()
    return seance
