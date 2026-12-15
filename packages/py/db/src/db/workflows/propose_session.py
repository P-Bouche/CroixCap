"""Workflow ``propose_session`` : lit l'état du cycle + plan macro + état du jour de la salle →
propose 2-3 options de séance écrites dans ``Seance`` (statut « proposee »).

Split lecture/écriture (ticket #34) : ``seance_du_jour`` lit l'état + les options déjà proposées
sans rien créer (GET) ; ``propose_session`` régénère les options (POST) en écartant d'abord les
propositions non choisies du même jour (toutes salles confondues). Statuts d'une ``Seance`` :
« proposee », « choisie », « ecartee », « realisee ».

Schéma : ``état cycle + contexte salle ──> workflow ──> 2-3 propositions``. Les règles du protocole
sont encodées telles quelles, jamais réinterprétées : palier qui monte uniquement si la séance est
sans chute ; chute en série 1-2 = redescente immédiate du palier ; pompe >= 8/10 = repos allongé ;
48 h de récup minimum ; une seule variable change à la fois ; calibrage sur les bleus, jamais les
rouges.
"""

from dataclasses import dataclass, field
from datetime import UTC, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlmodel import Session, select

from ..models.cycle_module import CycleModule
from ..models.exercise_db import ExerciseDB
from ..models.gym import Gym
from ..models.plan_macro import PlanMacro
from ..models.profile import Profile
from ..models.seance import Seance

RECUPERATION_MIN_HEURES = 48
SEUIL_POMPE_ALERTE = 8  # pompe notée 0-10 ; à 8/10 et au-delà, repos allongé
PALIER_COMPLET = "complet"

PARIS = ZoneInfo("Europe/Paris")


def limites_jour_paris(reference: datetime) -> tuple[datetime, datetime]:
    """Bornes [début, fin[ en UTC du jour calendaire Europe/Paris de ``reference`` (ticket #50 :
    les comparaisons « du jour » se font en heure de Paris, pas en UTC — entre 0h et 1h du matin,
    la date UTC est la veille). Une date naive est lue comme de l'UTC, comme partout ailleurs."""
    if reference.tzinfo is None:
        reference = reference.replace(tzinfo=UTC)
    jour = reference.astimezone(PARIS).date()
    debut = datetime.combine(jour, time.min, tzinfo=PARIS).astimezone(UTC)
    return debut, debut + timedelta(days=1)


def _filtre_du_jour(colonne: Any, reference: datetime) -> tuple[Any, Any]:
    """Prédicat « même jour Europe/Paris que ``reference`` » sur une colonne date, par plage UTC
    (portable SQLite/Postgres, contrairement à ``func.date`` qui travaille en UTC)."""
    debut, fin = limites_jour_paris(reference)
    return colonne >= debut, colonne < fin

# Noms des exercices ExerciseDB (seed « protocole perso") qui ancrent les propositions.
ECHAUFFEMENT = "Échauffement technique"
QUATRE_X_QUATRE = "4x4"
VOLUME_CONTINU = "Volume continu"
BLOC_KILTER = "Bloc limité sur Kilter"
DESCENTE_ETIREMENTS = "Descente + étirements"


@dataclass(frozen=True)
class OptionSeance:
    """Une option de séance proposée, écrite en ``Seance`` (statut « proposee »/« choisie »)."""

    titre: str
    description: str
    palier: str
    duree_minutes: int
    exercices: list[str]
    seance_id: int
    statut: str = "proposee"


@dataclass(frozen=True)
class PropositionSeance:
    """Ce que le workflow produit : le badge d'état du cycle + les 2-3 options proposées."""

    gym_nom: str
    palier_actuel: str
    palier_propose: str
    recuperation_restante_minutes: int
    repos_allonge: bool
    blocages_suggeres: list[str]
    options: list[OptionSeance]
    # Vague 2 (docs/PRODUCT.md, intention salle) : salle inconnue sans état du jour → l'app pose
    # ces 2-3 questions ciblées AVANT de créer la salle ; le profil est persisté à la réponse.
    questions_salle: list[str] = field(default_factory=list)
    # Fin de cycle (ticket #6) : le plan macro actif a atteint sa date de fin → re-scoring du
    # radar obligatoire avant la transition (workflow ``end_of_cycle_review``).
    fin_de_cycle: bool = False


def blocages_suggeres(gym: Gym) -> list[str]:
    """Chips de blocage contextuelles à la salle du jour : le Kilter n'est proposé que si la salle
    en est équipée (équipement déclaré dans ``Gym``), la météo plutôt en falaise (extérieur)."""
    suggérés = ["foule", "section_fermee", "fatigue"]
    if gym.etat_du_jour.get("kilter_disponible"):
        suggérés.append("kilter_indisponible")
    if gym.etat_du_jour.get("exterieur"):
        suggérés.append("meteo")
    return suggérés


def _plan_actif(session: Session, maintenant: datetime) -> PlanMacro | None:
    """Le plan macro couvrant aujourd'hui, sinon le plus récent."""
    plan = session.exec(
        select(PlanMacro)
        .where(PlanMacro.date_debut <= maintenant.date(), PlanMacro.date_fin >= maintenant.date())
        .order_by(PlanMacro.date_debut.desc())
    ).first()
    if plan is None:
        plan = session.exec(select(PlanMacro).order_by(PlanMacro.date_debut.desc())).first()
    return plan


def _module_actif(session: Session, maintenant: datetime) -> CycleModule:
    """Le module du plan macro couvrant aujourd'hui, sinon celui du plan le plus récent."""
    plan = _plan_actif(session, maintenant)
    if plan is not None:
        module = session.exec(
            select(CycleModule).where(CycleModule.plan_macro_id == plan.id).order_by(CycleModule.id)
        ).first()
        if module is not None:
            return module
    module = session.exec(select(CycleModule).order_by(CycleModule.id.desc())).first()
    if module is None:
        raise ValueError("Aucun CycleModule enregistré — le seed doit d'abord être appliqué.")
    return module


def fin_de_cycle(session: Session, maintenant: datetime) -> bool:
    """La fin de cycle est atteinte quand le plan macro actif dépasse sa ``date_fin``
    (détection partagée avec le workflow ``end_of_cycle_review`` et le badge d'état)."""
    plan = _plan_actif(session, maintenant)
    return plan is not None and plan.date_fin <= maintenant.date()


def _derniere_seance_realisee(session: Session, module_id: int) -> Seance | None:
    return session.exec(
        select(Seance)
        .where(Seance.cycle_module_id == module_id, Seance.statut == "realisee")
        .order_by(Seance.date.desc())
    ).first()


# Vague 2 (docs/PRODUCT.md, intention salle) : questions ciblées posées pour une salle inconnue,
# avant création — le profil de salle est appris par questions successives, jamais deviné.
QUESTIONS_SALLE = [
    "Fréquentation de la salle en ce moment : calme, modérée ou pleine ?",
    "Le Kilter (ou le panneau motorisé) est-il disponible ?",
    "Des sections sont-elles fermées aujourd'hui ?",
]


def _gym(session: Session, gym_nom: str | None, etat_du_jour: dict[str, Any] | None) -> Gym | None:
    """La salle demandée. Une salle inconnue n'est créée qu'avec son état du jour (profil appris) ;
    sinon ``None`` est renvoyé et l'appelant pose ``QUESTIONS_SALLE`` avant création (Vague 2)."""
    if gym_nom is None:
        gym = session.exec(select(Gym).order_by(Gym.id)).first()
        if gym is None:
            raise ValueError("Aucune salle enregistrée — passez `gym_nom` pour la créer.")
        return gym
    gym = session.exec(select(Gym).where(Gym.nom == gym_nom)).first()
    if gym is None:
        if etat_du_jour is None:
            return None
        gym = Gym(nom=gym_nom, etat_du_jour=etat_du_jour)
        session.add(gym)
        session.flush()
    elif etat_du_jour is not None:
        gym.etat_du_jour = etat_du_jour
        session.add(gym)
        session.flush()
    return gym


def _recuperation_restante_minutes(derniere: Seance | None, maintenant: datetime) -> int:
    """48 h de récup minimum entre deux séances."""
    if derniere is None:
        return 0
    date_seance = derniere.date.replace(tzinfo=UTC) if derniere.date.tzinfo is None else derniere.date
    ecoule = (maintenant - date_seance).total_seconds() / 60
    return max(0, int(RECUPERATION_MIN_HEURES * 60 - ecoule))


def _palier_propose(palier_actuel: str, derniere: Seance | None) -> str:
    """Palier proposé : monte d'un cran uniquement si la dernière séance est sans chute ;
    redescend immédiatement d'un cran en cas de chute (série 1-2). Jamais au-dessus."""
    if palier_actuel == PALIER_COMPLET:
        return PALIER_COMPLET
    courant = int(palier_actuel) if palier_actuel.isdigit() else 1
    if derniere is not None and derniere.chutes > 0:
        # shortcut: le schéma stocke un compteur de chutes sans la série, donc toute chute est
        # traitée comme une chute en série 1-2 — le côté sûr, jamais au-dessus du palier permis.
        return str(max(1, courant - 1))
    if derniere is not None:
        return str(courant + 1)
    return str(courant)


def _n_max_lieu(session: Session, gym: Gym) -> str:
    """N max du lieu : ``Gym.n_max`` (max salle), repli sur ``Profile.n_max`` ; falaise = son
    propre max renseigné dans ``Gym.n_max``."""
    if gym.n_max:
        return gym.n_max
    profil = session.exec(select(Profile).order_by(Profile.id)).first()
    if profil is None:
        raise ValueError("Aucun profil enregistré — le N max du lieu est inconnu.")
    return profil.n_max


def _calibrage(session: Session, gym: Gym, nom_exercice: str) -> str:
    """Cible de calibrage de l'exercice dans ce lieu (ticket #37). Salle « couleur » : la règle
    du protocole « bleus, jamais les rouges » (inchangée). Salle « grade » : « N max du lieu − k
    de l'exercice », k = ``ExerciseDB.cotations_sous_max`` signé (jamais de constante globale)."""
    if gym.representation == "couleur":
        return "sur les bleus (jamais les rouges)"
    n_max = _n_max_lieu(session, gym)
    exercice = session.exec(select(ExerciseDB).where(ExerciseDB.nom == nom_exercice)).first()
    k = exercice.cotations_sous_max if exercice is not None else 0
    if k < 0:
        return f"à {abs(k)} cotations sous le N max du lieu ({n_max} − {abs(k)})"
    if k > 0:
        return f"à {k} cotations au-dessus du N max du lieu ({n_max} + {k})"
    return f"au N max du lieu ({n_max})"


def _options(
    session: Session, palier: str, gym: Gym, recuperation_restante_minutes: int
) -> list[tuple[str, str, int, list[str]]]:
    """2-3 options ancrées sur ExerciseDB ; chaque option ne change qu'une seule variable."""
    if recuperation_restante_minutes > 0:
        heures, minutes = divmod(recuperation_restante_minutes, 60)
        return [
            (
                "Repos",
                f"48 h de récup minimum entre deux séances — récup restante : {heures} h {minutes:02d}.",
                0,
                [],
            )
        ]
    calibrage_4x4 = _calibrage(session, gym, QUATRE_X_QUATRE)
    calibrage_volume = _calibrage(session, gym, VOLUME_CONTINU)
    base = [ECHAUFFEMENT, QUATRE_X_QUATRE, DESCENTE_ETIREMENTS]
    options = [
        (
            f"4x4 — palier {palier}",
            f"4 séries de 4 voies calibrées {calibrage_4x4}, palier {palier}.",
            60,
            base,
        )
    ]
    if gym.etat_du_jour.get("kilter_disponible"):
        # Une seule variable change : le bloc Kilter s'ajoute au 4x4.
        options.append(
            (
                f"4x4 + bloc Kilter — palier {palier}",
                f"4x4 palier {palier} calibré {calibrage_4x4}, plus un bloc limité sur Kilter.",
                75,
                [ECHAUFFEMENT, QUATRE_X_QUATRE, BLOC_KILTER, DESCENTE_ETIREMENTS],
            )
        )
    # Une seule variable change : le bloc principal 4x4 est remplacé par du volume continu.
    options.append(
        (
            "Volume continu",
            f"Volume continu calibré {calibrage_volume}, en remplacement du 4x4 palier {palier}.",
            45,
            [ECHAUFFEMENT, VOLUME_CONTINU, DESCENTE_ETIREMENTS],
        )
    )
    return options


def _seance_du_jour_row(session: Session, maintenant: datetime) -> Seance | None:
    """La séance du jour : la plus récente (« choisie » ou « proposee ») du jour — la « proposee »
    la plus récente prime sur la « choisie » (ticket #51 : choisir ailleurs puis re-proposer ailleurs
    fait passer la salle du jour à la nouvelle salle). Jour calendaire en heure de Paris (#50)."""
    return session.exec(
        select(Seance)
        .where(
            *_filtre_du_jour(Seance.date, maintenant),
            Seance.statut.in_(["proposee", "choisie"]),
        )
        .order_by(Seance.date.desc(), Seance.id.desc())
    ).first()


def _gym_du_jour(session: Session, maintenant: datetime) -> Gym:
    """Salle du jour = ``Seance.gym_id`` de la séance du jour, repli sur la salle seed par défaut."""
    seance = _seance_du_jour_row(session, maintenant)
    if seance is not None:
        gym = session.get(Gym, seance.gym_id)
        if gym is not None:
            return gym
    gym = session.exec(select(Gym).order_by(Gym.id)).first()
    if gym is None:
        raise ValueError("Aucune salle enregistrée — passez `gym_nom` pour la créer.")
    return gym


def _options_du_jour(
    session: Session, module: CycleModule, gym: Gym, maintenant: datetime
) -> tuple[int, bool, str, list[OptionSeance]]:
    """Badge d'état du cycle + options déjà écrites en ``Seance`` pour la salle du jour.

    Les titres/descriptions ne vivent pas en base : ils sont recalculés à l'identique (les options
    sont déterministes) et appairés aux ``Seance`` du jour par clé stable (``duree_minutes``), jamais
    par ordre de création : si l'état du jour a changé entre POST et GET (ou après un choix, qui
    écarte les autres propositions), le badge « choisie » reste sur la bonne séance.
    """
    derniere = _derniere_seance_realisee(session, module.id)
    recuperation = _recuperation_restante_minutes(derniere, maintenant)
    palier = _palier_propose(module.palier_actuel, derniere)
    repos_allonge = derniere is not None and any(p >= SEUIL_POMPE_ALERTE for p in derniere.pompe_par_serie)
    seances = session.exec(
        select(Seance)
        .where(
            *_filtre_du_jour(Seance.date, maintenant),
            Seance.gym_id == gym.id,
            Seance.statut.in_(["proposee", "choisie"]),
        )
        .order_by(Seance.id)
    ).all()
    calcules = _options(session, palier, gym, recuperation)
    seances_par_duree = {s.duree_minutes: s for s in seances}
    options = [
        OptionSeance(
            titre=titre,
            description=description,
            palier=palier,
            duree_minutes=duree,
            exercices=exercices,
            seance_id=seance.id,
            statut=seance.statut,
        )
        for titre, description, duree, exercices in calcules
        # Une option recalculée sans Seance du jour (écartée par un choix, ou rendue caduque par un
        # changement d'état du jour) n'apparaît plus ; jamais de badge sur une mauvaise séance.
        if (seance := seances_par_duree.get(duree)) is not None
    ]
    return recuperation, repos_allonge, palier, options


def seance_du_jour(session: Session, maintenant: datetime | None = None) -> PropositionSeance:
    """Lecture seule (GET) : l'état du cycle + les options déjà proposées aujourd'hui dans la
    salle du jour. Ne crée ni ne modifie rien.
    """
    maintenant = maintenant or datetime.now(UTC)
    module = _module_actif(session, maintenant)
    gym = _gym_du_jour(session, maintenant)
    recuperation, repos_allonge, palier, options = _options_du_jour(session, module, gym, maintenant)
    return PropositionSeance(
        gym_nom=gym.nom,
        palier_actuel=module.palier_actuel,
        palier_propose=palier,
        recuperation_restante_minutes=recuperation,
        repos_allonge=repos_allonge,
        blocages_suggeres=blocages_suggeres(gym),
        options=options,
        fin_de_cycle=fin_de_cycle(session, maintenant),
    )


def propose_session(
    session: Session,
    *,
    gym_nom: str | None = None,
    etat_du_jour: dict[str, Any] | None = None,
    maintenant: datetime | None = None,
) -> PropositionSeance:
    """Lit l'état en base (cycle, plan macro, salle) et écrit 2-3 ``Seance`` « proposee ».

    Ménage auto avant écriture : les propositions non choisies du même jour passent au statut
    « ecartee », y compris les « zombie » d'autres salles (une seule proposition vivante par jour).
    Le workflow lit l'état en base plutôt que de le recevoir en paramètre : il ne décide jamais
    sur un état périmé.
    """
    maintenant = maintenant or datetime.now(UTC)
    module = _module_actif(session, maintenant)
    gym = _gym(session, gym_nom, etat_du_jour)
    if gym is None:
        # Salle inconnue sans état du jour (Vague 2, intention salle) : aucune écriture, aucune
        # salle créée — l'app pose les questions ciblées et construira le profil à la réponse.
        assert gym_nom is not None
        derniere = _derniere_seance_realisee(session, module.id)
        return PropositionSeance(
            gym_nom=gym_nom,
            palier_actuel=module.palier_actuel,
            palier_propose=_palier_propose(module.palier_actuel, derniere),
            recuperation_restante_minutes=_recuperation_restante_minutes(derniere, maintenant),
            repos_allonge=derniere is not None
            and any(p >= SEUIL_POMPE_ALERTE for p in derniere.pompe_par_serie),
            blocages_suggeres=[],
            options=[],
            questions_salle=list(QUESTIONS_SALLE),
            fin_de_cycle=fin_de_cycle(session, maintenant),
        )
    for ancienne in session.exec(
        select(Seance).where(
            Seance.statut == "proposee",
            *_filtre_du_jour(Seance.date, maintenant),
        )
    ).all():
        ancienne.statut = "ecartee"
        session.add(ancienne)
    session.flush()
    derniere = _derniere_seance_realisee(session, module.id)
    recuperation = _recuperation_restante_minutes(derniere, maintenant)
    palier = _palier_propose(module.palier_actuel, derniere)
    repos_allonge = derniere is not None and any(p >= SEUIL_POMPE_ALERTE for p in derniere.pompe_par_serie)

    options: list[OptionSeance] = []
    for titre, description, duree, exercices in _options(session, palier, gym, recuperation):
        seance = Seance(
            date=maintenant,
            statut="proposee",
            cycle_module_id=module.id,
            gym_id=gym.id,
            palier=palier,
            duree_minutes=duree,
        )
        session.add(seance)
        session.flush()
        options.append(
            OptionSeance(
                titre=titre,
                description=description,
                palier=palier,
                duree_minutes=duree,
                exercices=exercices,
                seance_id=seance.id,
            )
        )
    session.commit()

    return PropositionSeance(
        gym_nom=gym.nom,
        palier_actuel=module.palier_actuel,
        palier_propose=palier,
        recuperation_restante_minutes=recuperation,
        repos_allonge=repos_allonge,
        blocages_suggeres=blocages_suggeres(gym),
        options=options,
        fin_de_cycle=fin_de_cycle(session, maintenant),
    )


def choisir_seance(session: Session, seance_id: int) -> Seance:
    """Enregistre le choix de Paul : la proposition choisie passe « choisie », les autres proposées
    du même jour dans la même salle passent « ecartee » (rien n'est supprimé)."""
    choisie = session.get(Seance, seance_id)
    if choisie is None or choisie.statut != "proposee":
        raise ValueError(f"Séance {seance_id} inconnue ou non proposée.")
    choisie.statut = "choisie"
    session.add(choisie)
    autres = session.exec(
        select(Seance).where(
            Seance.statut == "proposee",
            Seance.gym_id == choisie.gym_id,
            Seance.id != choisie.id,
            *_filtre_du_jour(Seance.date, choisie.date),
        )
    ).all()
    for autre in autres:
        autre.statut = "ecartee"
        session.add(autre)
    session.commit()
    return choisie
