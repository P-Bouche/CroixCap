"""Workflow ``adapt_session`` : un blocage déclaré en direct à la salle → 2-3 adaptations
conformes aux règles du cycle actif, une seule variable change à la fois.

Schéma : ``blocage ──> règles du cycle ──> substitutions possibles (1 variable max)``. Où vivent
les règles : les règles de progression (paliers, chutes, pompe, récup, « une seule variable à la
fois ») vivent dans ``CycleModule.regles_progression`` — ce sont des données, par cycle ; le
moteur de substitution vit ici, en code, et les applique telles quelles : il ne les réinterprète
ni ne les optimise. Calibrage sur les bleus, jamais les rouges ; le palier ne monte jamais par
une adaptation, il ne peut que descendre.
"""

from dataclasses import dataclass

from sqlmodel import Session, select

from ..models.cycle_module import CycleModule
from ..models.exercise_db import ExerciseDB
from ..models.gym import Gym
from ..models.seance import Seance

BLOCAGES_CANONIQUES = ("kilter", "foule", "section_fermee", "fatigue", "meteo")

# Mots-clés du texte libre du chat → blocage canonique.
_MOTS_CLES: dict[str, str] = {
    "kilter": "kilter",
    "foule": "foule",
    "pleine": "foule",
    "monde": "foule",
    "ferme": "section_fermee",
    "section": "section_fermee",
    "fatigue": "fatigue",
    "fatigué": "fatigue",
    "pompe": "fatigue",
    "meteo": "meteo",
    "météo": "meteo",
    "pleut": "meteo",
    "pluie": "meteo",
    "falaise": "meteo",
}

ECHAUFFEMENT = "Échauffement technique"
QUATRE_X_QUATRE = "4x4"
BLOC_KILTER = "Bloc limité sur Kilter"
DESCENTE_ETIREMENTS = "Descente + étirements"


@dataclass(frozen=True)
class OptionAdaptation:
    """Une adaptation proposée : une seule variable change, les autres restent telles quelles."""

    titre: str
    description: str
    variable_changee: str
    exercices: list[str]


@dataclass(frozen=True)
class AdaptationSeance:
    """Ce que le workflow produit : le blocage canonique + les 2-3 adaptations proposées."""

    blocage: str
    options: list[OptionAdaptation]


def interpreter_blocage(texte: str) -> str:
    """Le texte libre du chat → le blocage canonique (kilter, foule, section fermée, fatigue,
    météo). Lève ``ValueError`` si rien ne s'apparente à un blocage connu."""
    texte = texte.strip().lower()
    if texte in BLOCAGES_CANONIQUES:
        return texte
    for mot_cle, blocage in _MOTS_CLES.items():
        if mot_cle in texte:
            return blocage
    raise ValueError(f"Aucun blocage reconnu dans : {texte!r}")


def blocages_contextuels(session: Session, gym_nom: str | None = None) -> list[str]:
    """Les chips « Quelque chose bloque » du jour, contextuels à la salle : « Kilter indisponible »
    uniquement si la salle déclare un Kilter, « météo » plutôt en falaise ; foule, section fermée
    et fatigue se déclarent partout."""
    gym = (
        session.exec(select(Gym).where(Gym.nom == gym_nom)).first()
        if gym_nom is not None
        else session.exec(select(Gym).order_by(Gym.id)).first()
    )
    if gym is None:
        raise ValueError("Aucune salle enregistrée — passez `gym_nom`.")
    chips = ["foule", "section_fermee", "fatigue"]
    if gym.etat_du_jour.get("kilter_disponible"):
        chips.append("kilter")
    if gym.etat_du_jour.get("falaise"):
        chips.append("meteo")
    return chips


def _blocs_alternatifs(
    session: Session, domaine: str, exclus: list[str], equipement_interdit: str | None = None
) -> list[str]:
    """Blocs de substitution de même domaine radar dans ``ExerciseDB``, sans l'équipement bloqué."""
    return [
        ex.nom
        for ex in session.exec(
            select(ExerciseDB)
            .where(ExerciseDB.domaine_radar == domaine, ExerciseDB.source == "protocole perso")
            .order_by(ExerciseDB.id)
        ).all()
        if ex.nom not in exclus and ex.equipement != equipement_interdit
    ][:2]


def _options(
    session: Session,
    seance: Seance,
    module: CycleModule,
    gym: Gym,
    blocage: str,
) -> list[OptionAdaptation]:
    """2-3 adaptations, une seule variable change à la fois, calibrage bleus jamais rouges."""
    palier = seance.palier or module.palier_actuel
    base = [ECHAUFFEMENT, QUATRE_X_QUATRE, DESCENTE_ETIREMENTS]
    if gym.etat_du_jour.get("kilter_disponible"):
        # shortcut: le contenu choisi n'est pas stocké dans Seance — la base reconstruit le 4x4
        # du module (Kilter si la salle en est équipée), sans se souvenir d'un éventuel volume continu.
        base = [ECHAUFFEMENT, QUATRE_X_QUATRE, BLOC_KILTER, DESCENTE_ETIREMENTS]

    if blocage in ("kilter", "section_fermee"):
        # Substitution par un bloc alternatif de même domaine : seul le bloc technique bouge.
        domaine = "Technique" if blocage == "kilter" else "Physique"
        remplace = BLOC_KILTER if blocage == "kilter" else QUATRE_X_QUATRE
        equipement_interdit = "Kilter" if blocage == "kilter" else None
        options: list[OptionAdaptation] = []
        for nom in _blocs_alternatifs(session, domaine, base, equipement_interdit):
            options.append(
                OptionAdaptation(
                    titre=f"{nom} à la place du bloc bloqué — palier {palier}",
                    description=f"{nom} remplace {remplace} (même domaine {domaine}), le reste ne change pas. Calibré sur les bleus, jamais les rouges.",
                    variable_changee=f"bloc {domaine.lower()}",
                    exercices=[nom if bloc == remplace else bloc for bloc in base],
                )
            )
        return options or _options_foule(base, palier)
    if blocage == "foule":
        return _options_foule(base, palier)
    if blocage == "fatigue":
        # Volume réduit, même structure : seule une variable (voies par série, ou palier) bouge.
        return [
            OptionAdaptation(
                titre=f"4x3 — volume réduit, palier {palier}",
                description="Même structure (4 séries), 3 voies par série au lieu de 4. Calibré sur les bleus, jamais les rouges.",
                variable_changee="voies par série",
                exercices=list(base),
            ),
            OptionAdaptation(
                titre=f"4x4 — palier {palier} redescendu d'un cran",
                description=f"4 séries de 4 voies inchangées, palier {palier} redescendu d'un cran uniquement. Calibré sur les bleus, jamais les rouges.",
                variable_changee="palier",
                exercices=list(base),
            ),
        ]
    if blocage == "meteo":
        return [
            OptionAdaptation(
                titre="Reporter la sortie — repos",
                description="La falaise est injouable : sortie reportée, 48 h de récup minimum respectées.",
                variable_changee="séance reportée",
                exercices=[],
            ),
            OptionAdaptation(
                titre="Séance en salle à la place — même contenu",
                description=f"Le contenu ne change pas, seul le lieu : la séance se fait en salle, palier {palier}, calibré sur les bleus.",
                variable_changee="lieu",
                exercices=list(base),
            ),
        ]
    raise ValueError(f"Blocage inconnu : {blocage!r}")


def _options_foule(base: list[str], palier: str) -> list[OptionAdaptation]:
    # Salle pleine ou section fermée : seul le bloc principal 4x4 est remplacé.
    substitutions = [
        ("Volume continu", "du volume continu calibré sur les bleus (jamais les rouges)"),
        ("Cycles pompe/récup", "des cycles pompe/récup calibrés sur les bleus (jamais les rouges)"),
    ]
    return [
        OptionAdaptation(
            titre=f"{nom} à la place du 4x4 — palier {palier}",
            description=f"Le 4x4 palier {palier} est remplacé par {description}, le reste ne change pas.",
            variable_changee="bloc principal",
            exercices=[nom if bloc == QUATRE_X_QUATRE else bloc for bloc in base],
        )
        for nom, description in substitutions
    ]


def adapt_session(session: Session, seance_id: int, blocage: str) -> AdaptationSeance:
    """Déclare le blocage sur la séance du jour et propose 2-3 adaptations conformes aux règles du
    cycle actif. Le blocage (canonique ou texte libre) est enregistré dans la ``Seance`` dès la
    déclaration ; le choix de Paul l'est via ``choisir_adaptation``."""
    blocage = interpreter_blocage(blocage)
    seance = session.get(Seance, seance_id)
    if seance is None:
        raise ValueError(f"Séance {seance_id} inconnue.")
    module = session.get(CycleModule, seance.cycle_module_id)
    gym = session.get(Gym, seance.gym_id)
    seance.blocages = [blocage]
    session.add(seance)
    session.commit()
    return AdaptationSeance(blocage=blocage, options=_options(session, seance, module, gym, blocage))


def choisir_adaptation(session: Session, seance_id: int, adaptation: str) -> Seance:
    """Enregistre le choix de Paul : l'adaptation choisie est écrite dans la ``Seance``."""
    seance = session.get(Seance, seance_id)
    if seance is None:
        raise ValueError(f"Séance {seance_id} inconnue.")
    seance.adaptation_choisie = adaptation
    session.add(seance)
    session.commit()
    return seance
