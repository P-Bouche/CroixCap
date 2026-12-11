"""Le workflow ``propose_session``, vérifié sur une base SQLite en mémoire seedée.

Seam testé : ``db.workflows.propose_session.propose_session`` / ``choisir_seance``. Le workflow lit
l'état du cycle (palier actuel + dernière séance réalisée), le plan macro et l'état du jour de la
salle, puis écrit 2-3 ``Seance`` au statut « proposee ». Les règles du protocole sont encodées telles
quelles : palier qui monte uniquement si la séance est sans chute, chute en série 1-2 = redescente
immédiate, pompe >= 8/10 = repos allongé, 48 h de récup minimum, une seule variable change à la
fois, calibrage sur les bleus jamais les rouges.
"""

from datetime import UTC, datetime, timedelta

import pytest
from db.models.cycle_module import CycleModule
from db.models.exercise_db import ExerciseDB
from db.models.gym import Gym
from db.models.seance import Seance
from db.seed import seed
from db.workflows.propose_session import choisir_seance, propose_session, seance_du_jour
from sqlalchemy import create_engine
from sqlmodel import Session, select

MAINTENANT = datetime(2026, 12, 5, 18, 0, tzinfo=UTC)

# Ticket #50 : 2026-12-04 23:30 UTC = 00:30 heure de Paris le 5 décembre ; 2026-12-05 08:00 UTC =
# 09:00 heure de Paris le 5 décembre. Entre 0h et 1h à Paris, la date UTC est la veille.
MINUIT_TRENTE_PARIS = datetime(2026, 12, 4, 23, 30, tzinfo=UTC)  # 00:30 heure de Paris, 5 déc.
MATIN_PARIS = datetime(2026, 12, 5, 8, 0, tzinfo=UTC)  # 09:00 heure de Paris, 5 déc.
SOIR_VEILLE_PARIS = datetime(2026, 12, 4, 20, 0, tzinfo=UTC)  # 21:00 heure de Paris, 4 déc.


@pytest.fixture
def session() -> Session:
    engine = create_engine("sqlite://")
    from db import metadata

    metadata.create_all(engine)
    with Session(engine) as session:
        seed(session)
        yield session


def _derniere_seance_realisee(
    session: Session, *, palier: str, chutes: int, pompe: list[int], il_y_a_heures: float
) -> Seance:
    module = session.exec(select(CycleModule).where(CycleModule.nom == "resi")).one()
    gym = session.exec(select(Gym).where(Gym.nom == "BlocParty")).one()
    seance = Seance(
        date=MAINTENANT - timedelta(hours=il_y_a_heures),
        statut="realisee",
        cycle_module_id=module.id,
        gym_id=gym.id,
        palier=palier,
        chutes=chutes,
        pompe_par_serie=pompe,
        repos_reels_minutes=180,
        duree_minutes=60,
    )
    session.add(seance)
    session.commit()
    return seance


def test_derniere_seance_4x4_sans_chute_propose_le_palier_suivant_jamais_au_dessus(
    session: Session,
) -> None:
    """Scénario du ticket : dernière séance 4x4 palier 2 sans chute → palier 2 confirmé (ou 3 si la
    règle est remplie), jamais au-dessus."""
    module = session.exec(select(CycleModule).where(CycleModule.nom == "resi")).one()
    module.palier_actuel = "2"
    session.add(module)
    session.commit()
    _derniere_seance_realisee(session, palier="2", chutes=0, pompe=[5, 5, 6, 5], il_y_a_heures=72)

    proposition = propose_session(session, maintenant=MAINTENANT)

    assert proposition.palier_actuel == "2"
    # Règle remplie (séance sans chute) : le palier monte, d'un seul cran, jamais au-dessus.
    assert proposition.palier_propose in {"2", "3"}
    assert int(proposition.palier_propose) <= 3
    assert 2 <= len(proposition.options) <= 3
    assert all(o.palier == proposition.palier_propose for o in proposition.options)
    proposees = session.exec(select(Seance).where(Seance.statut == "proposee")).all()
    assert len(proposees) == len(proposition.options)
    assert all(s.palier == proposition.palier_propose for s in proposees)


def test_chute_en_serie_1_2_redescend_le_palier_immediatement(session: Session) -> None:
    module = session.exec(select(CycleModule).where(CycleModule.nom == "resi")).one()
    module.palier_actuel = "2"
    session.add(module)
    session.commit()
    _derniere_seance_realisee(session, palier="2", chutes=1, pompe=[6, 7, 5, 5], il_y_a_heures=72)

    proposition = propose_session(session, maintenant=MAINTENANT)

    assert proposition.palier_propose == "1"


def test_pompe_a_8_sur_10_declenche_le_repos_allonge(session: Session) -> None:
    _derniere_seance_realisee(session, palier="1", chutes=0, pompe=[6, 8, 7, 6], il_y_a_heures=72)

    proposition = propose_session(session, maintenant=MAINTENANT)

    assert proposition.repos_allonge is True


def test_48_heures_de_recuperation_minimum_entre_deux_seances(session: Session) -> None:
    _derniere_seance_realisee(session, palier="1", chutes=0, pompe=[5, 5, 5, 5], il_y_a_heures=12)

    proposition = propose_session(session, maintenant=MAINTENANT)

    assert proposition.recuperation_restante_minutes == 36 * 60
    # Tant que la récup n'est pas faite, la seule proposition conforme est le repos.
    assert len(proposition.options) == 1
    assert proposition.options[0].titre == "Repos"


def test_salle_non_enregistree_cree_le_gym_a_la_volee_et_propose_dans_ce_contexte(
    session: Session,
) -> None:
    etat = {"frequentation": "calme", "sections_fermees": [], "kilter_disponible": False}

    proposition = propose_session(
        session, gym_nom="Annot", etat_du_jour=etat, maintenant=MAINTENANT
    )

    gym = session.exec(select(Gym).where(Gym.nom == "Annot")).one()
    assert gym.etat_du_jour["kilter_disponible"] is False
    assert proposition.gym_nom == "Annot"
    assert 2 <= len(proposition.options) <= 3
    assert all(s.gym_id == gym.id for s in session.exec(select(Seance).where(Seance.statut == "proposee")).all())


def test_kilter_indisponible_ne_propose_pas_de_bloc_kilter(session: Session) -> None:
    gym = session.exec(select(Gym).where(Gym.nom == "BlocParty")).one()
    gym.etat_du_jour = {**gym.etat_du_jour, "kilter_disponible": False}
    session.add(gym)
    session.commit()

    proposition = propose_session(session, maintenant=MAINTENANT)

    assert all("Kilter" not in ex for o in proposition.options for ex in o.exercices)
    assert 2 <= len(proposition.options) <= 3


def test_les_options_sont_ancrees_sur_exercisedb_et_calibrees_sur_les_bleus(
    session: Session,
) -> None:
    noms_db = {e.nom for e in session.exec(select(ExerciseDB)).all()}

    proposition = propose_session(session, maintenant=MAINTENANT)

    for option in proposition.options:
        assert set(option.exercices) <= noms_db
    option_4x4 = next(o for o in proposition.options if "4x4" in o.titre)
    assert "bleus" in option_4x4.description
    assert "rouges" in option_4x4.description


def test_une_seule_variable_change_entre_les_options(session: Session) -> None:
    proposition = propose_session(session, maintenant=MAINTENANT)
    options = proposition.options

    assert len({o.titre for o in options}) == len(options)
    base = options[0].exercices
    for option in options[1:]:
        # Une seule variable change par rapport à la proposition de base : au plus un
        # ajout/remplacement d'un seul bloc.
        assert len(set(base) ^ set(option.exercices)) <= 2


def test_choisir_seance_pose_choisie_et_ecarte_les_autres_proposees_du_jour(
    session: Session,
) -> None:
    proposition = propose_session(session, maintenant=MAINTENANT)
    choisie = proposition.options[0]

    choisir_seance(session, chosen_id := choisie.seance_id)

    choisie_db = session.get(Seance, chosen_id)
    assert choisie_db is not None
    assert choisie_db.statut == "choisie"
    ecartees = session.exec(select(Seance).where(Seance.statut == "ecartee")).all()
    assert len(ecartees) == len(proposition.options) - 1
    assert all(s.id != chosen_id for s in ecartees)
    # Aucune proposition n'est supprimée : le choix reste rejouable après refetch.
    assert session.exec(select(Seance).where(Seance.statut == "proposee")).all() == []


def test_seance_du_jour_ne_cree_rien_et_lit_les_proposees_du_jour(session: Session) -> None:
    """GET /seance/du-jour : lecture seule — aucune ``Seance`` créée, salle = repli seed."""
    avant = session.exec(select(Seance)).all()

    proposition = seance_du_jour(session, maintenant=MAINTENANT)

    assert session.exec(select(Seance)).all() == avant
    assert proposition.gym_nom == "BlocParty"
    assert proposition.options == []


def test_seance_du_jour_apres_proposition_lit_les_options_proposees(session: Session) -> None:
    propose_session(session, maintenant=MAINTENANT)

    proposition = seance_du_jour(session, maintenant=MAINTENANT)

    assert proposition.gym_nom == "BlocParty"
    assert len(proposition.options) == 3
    assert all(o.statut == "proposee" for o in proposition.options)


def test_seance_du_jour_apres_choix_persiste_le_choix_au_refetch(session: Session) -> None:
    proposition = propose_session(session, maintenant=MAINTENANT)
    choisie = proposition.options[0]

    choisir_seance(session, choisie.seance_id)
    relue = seance_du_jour(session, maintenant=MAINTENANT)

    options = {o.seance_id: o for o in relue.options}
    assert options[choisie.seance_id].statut == "choisie"
    assert all(o.statut == "ecartee" for o in relue.options if o.seance_id != choisie.seance_id)


def test_propose_session_fait_le_menage_des_proposees_non_choisies_du_jour(
    session: Session,
) -> None:
    premiere = propose_session(session, maintenant=MAINTENANT)

    seconde = propose_session(session, maintenant=MAINTENANT)

    ecartees = session.exec(select(Seance).where(Seance.statut == "ecartee")).all()
    assert {s.id for s in ecartees} == {o.seance_id for o in premiere.options}
    proposees = session.exec(select(Seance).where(Seance.statut == "proposee")).all()
    assert {s.id for s in proposees} == {o.seance_id for o in seconde.options}


def test_salle_en_grades_propose_une_cible_n_max_du_lieu_moins_k(session: Session) -> None:
    """Ticket #37 : en salle « grade » (ex. falaise Annot, créée à la volée), la cible de
    calibrage est « N max du lieu − k de l'exercice » — repli N max sur Profile (7a), k du 4x4
    = −2. La règle « bleus » n'a pas de sens hors salle couleur."""
    proposition = propose_session(
        session,
        gym_nom="Annot",
        etat_du_jour={"kilter_disponible": False, "exterieur": True},
        maintenant=MAINTENANT,
    )

    gym = session.exec(select(Gym).where(Gym.nom == "Annot")).one()
    assert gym.representation == "grade"
    option_4x4 = next(o for o in proposition.options if "4x4" in o.titre)
    assert "2 cotations sous le N max du lieu (7a − 2)" in option_4x4.description
    assert "bleus" not in option_4x4.description


def test_le_n_max_propre_de_la_salle_remplace_celui_du_profil(session: Session) -> None:
    """Ticket #37 : ``Gym.n_max`` (max salle) prime sur ``Profile.n_max`` pour la cible."""
    session.add(Gym(nom="SalleGrade", representation="grade", echelle="french", n_max="6c"))
    session.commit()

    proposition = propose_session(session, gym_nom="SalleGrade", maintenant=MAINTENANT)

    option_4x4 = next(o for o in proposition.options if "4x4" in o.titre)
    assert "(6c − 2)" in option_4x4.description
    assert "7a" not in option_4x4.description


def test_salle_couleur_garde_la_regle_bleus_jamais_les_rouges(session: Session) -> None:
    """Ticket #37 : en salle « couleur », la règle du protocole est inchangée."""
    gym = session.exec(select(Gym).where(Gym.nom == "BlocParty")).one()
    assert gym.representation == "couleur"

    proposition = propose_session(session, maintenant=MAINTENANT)

    option_4x4 = next(o for o in proposition.options if "4x4" in o.titre)
    assert "bleus" in option_4x4.description
    assert "rouges" in option_4x4.description


def test_le_badge_choisie_reste_sur_la_bonne_seance_si_etat_du_jour_change(
    session: Session,
) -> None:
    """Régression revue #34 : si ``etat_du_jour`` change entre le POST (proposer) et le GET
    (du-jour), les options recalculées ne sont plus dans le même ordre/count que les ``Seance``
    stockées — le badge « choisie » doit rester sur le bon ``seance_id``, jamais sur un autre."""
    proposition = propose_session(session, maintenant=MAINTENANT)
    choisie = proposition.options[-1]  # « Volume continu », présent avec ou sans Kilter
    choisir_seance(session, choisie.seance_id)
    gym = session.exec(select(Gym).where(Gym.nom == "BlocParty")).one()
    gym.etat_du_jour = {**gym.etat_du_jour, "kilter_disponible": False}
    session.add(gym)
    session.commit()

    relue = seance_du_jour(session, maintenant=MAINTENANT)

    options = {o.seance_id: o for o in relue.options}
    assert choisie.seance_id in options
    assert options[choisie.seance_id].statut == "choisie"
    assert options[choisie.seance_id].titre == choisie.titre
    assert all(o.statut == "proposee" for o in relue.options if o.seance_id != choisie.seance_id)


def test_proposer_dans_une_autre_salle_persiste_la_salle_du_jour_au_refetch(
    session: Session,
) -> None:
    propose_session(session, maintenant=MAINTENANT)

    propose_session(
        session,
        gym_nom="Annot",
        etat_du_jour={"kilter_disponible": False, "frequentation": "calme"},
        maintenant=MAINTENANT,
    )
    relue = seance_du_jour(session, maintenant=MAINTENANT)

    assert relue.gym_nom == "Annot"
    assert all(o.statut == "proposee" for o in relue.options)


def test_modifier_le_n_max_du_profil_recalcule_le_calibrage_du_lieu(session: Session) -> None:
    """Ticket #36 (conséquence actée vers T4/#37) : modifier le N max du Profile via
    ``maj_profil`` recalcule la cible de calibrage d'un lieu en « grade » — la prochaine
    proposition à Annot cible « 7b − 2 », pas l'ancien « 7a − 2 »."""
    from db.accessors.profile import maj_profil
    from db.seed import RADAR_PAUL

    maj_profil(
        session,
        objectif_principal="Passer 7b",
        objectifs_secondaires=[],
        n_max="7b",
        n_a_vue="7a",
        radar=RADAR_PAUL,
        plus="",
        moins="",
    )

    proposition = propose_session(
        session,
        gym_nom="Annot",
        etat_du_jour={"kilter_disponible": False, "exterieur": True},
        maintenant=MAINTENANT,
    )

    option_4x4 = next(o for o in proposition.options if "4x4" in o.titre)
    assert "(7b − 2)" in option_4x4.description
    assert "7a" not in option_4x4.description


def test_seance_proposee_a_00h30_heure_de_paris_est_retrouee_le_meme_matin(
    session: Session,
) -> None:
    """Ticket #50 (critère d'acceptation) : une séance proposée à 00h30 heure de Paris (veille en
    UTC) est retrouvée par ``seance_du_jour`` le lendemain matin à Paris — comparaison « du jour »
    en Europe/Paris, pas en UTC."""
    propose_session(session, maintenant=MINUIT_TRENTE_PARIS)

    relue = seance_du_jour(session, maintenant=MATIN_PARIS)

    assert relue.gym_nom == "BlocParty"
    assert len(relue.options) == 3
    assert all(o.statut == "proposee" for o in relue.options)


def test_seance_de_la_veille_heure_de_paris_n_est_pas_du_jour(session: Session) -> None:
    """Ticket #50 : garde-fou — une séance de la veille (heure de Paris) n'est pas « du jour »."""
    propose_session(session, maintenant=SOIR_VEILLE_PARIS)

    relue = seance_du_jour(session, maintenant=MATIN_PARIS)

    assert relue.options == []


def test_menage_du_jour_en_heure_de_paris_ecarte_les_proposees_de_00h30_le_meme_matin(
    session: Session,
) -> None:
    """Ticket #50 : le ménage de ``propose_session`` écarte les propositions non choisies du même
    jour Europe/Paris (00h30 et 09h00 à Paris = même jour, deux jours en UTC)."""
    premiere = propose_session(session, maintenant=MINUIT_TRENTE_PARIS)

    seconde = propose_session(session, maintenant=MATIN_PARIS)

    ecartees = session.exec(select(Seance).where(Seance.statut == "ecartee")).all()
    assert {s.id for s in ecartees} == {o.seance_id for o in premiere.options}
    proposees = session.exec(select(Seance).where(Seance.statut == "proposee")).all()
    assert {s.id for s in proposees} == {o.seance_id for o in seconde.options}


def test_choisir_ecarte_aussi_les_proposees_du_meme_jour_paris_mais_jour_utc_different(
    session: Session,
) -> None:
    """Ticket #50 : ``choisir_seance`` écarte les autres propositions du même jour Europe/Paris,
    même si leur date UTC tombe un autre jour calendaire."""
    proposition = propose_session(session, maintenant=MINUIT_TRENTE_PARIS)
    choisie = proposition.options[0]
    module = session.exec(select(CycleModule).where(CycleModule.nom == "resi")).one()
    gym = session.exec(select(Gym).where(Gym.nom == "BlocParty")).one()
    autre = Seance(
        date=MATIN_PARIS,  # 09:00 heure de Paris = même jour Paris, jour UTC suivant
        statut="proposee",
        cycle_module_id=module.id,
        gym_id=gym.id,
        duree_minutes=45,
    )
    session.add(autre)
    session.commit()

    choisir_seance(session, choisie.seance_id)

    assert session.get(Seance, autre.id).statut == "ecartee"


def test_calibrage_grade_signe_par_exercice_pas_de_constante_globale(session: Session) -> None:
    """Ticket #37, scénario qui casse : en salle « grade », chaque option reflète le k signé de
    SON exercice (4x4 = −2, Volume continu = −3) — un calibrage avec une constante globale
    (ex. tout à −2) fait échouer ce test."""
    proposition = propose_session(
        session,
        gym_nom="Annot",
        etat_du_jour={"kilter_disponible": False, "exterieur": True},
        maintenant=MAINTENANT,
    )

    options = {o.titre: o for o in proposition.options}
    assert "(7a − 2)" in options["4x4 — palier 1"].description
    assert "(7a − 3)" in options["Volume continu"].description


def test_salle_du_jour_la_proposee_la_plus_recente_prime_sur_la_choisie(session: Session) -> None:
    """Ticket #51 (test de régression) : choisir à Annot le matin puis re-proposer à BlocParty
    l'après-midi → le GET affiche la salle des propositions les plus récentes (BlocParty) et liste
    ses options, pas la « choisie » restée à Annot."""
    matin = MAINTENANT - timedelta(hours=4)
    propose_session(
        session,
        gym_nom="Annot",
        etat_du_jour={"kilter_disponible": False, "frequentation": "calme"},
        maintenant=matin,
    )
    choisie = session.exec(
        select(Seance).where(Seance.statut == "proposee", Seance.gym_id != None)  # noqa: E711
    ).first()
    choisir_seance(session, choisie.id)

    propose_session(session, gym_nom="BlocParty", maintenant=MAINTENANT)
    relue = seance_du_jour(session, maintenant=MAINTENANT)

    assert relue.gym_nom == "BlocParty"
    assert len(relue.options) == 3
    assert all(o.statut == "proposee" for o in relue.options)

def test_propose_session_ecarte_aussi_les_proposees_zombie_des_autres_salles_du_jour(
    session: Session,
) -> None:
    """Ticket #52 : une proposition non choisie d'une AUTRE salle le même jour est « zombie » :
    le ménage de ``propose_session`` l'écarte aussi, pas seulement la salle du jour."""
    premiere = propose_session(session, maintenant=MAINTENANT)

    # Vague 2 (#76) : salle inconnue → on fournit l'état du jour (profil appris) pour la créer.
    seconde = propose_session(
        session,
        gym_nom="Salle Zombie",
        etat_du_jour={"frequentation": "calme"},
        maintenant=MAINTENANT,
    )

    ecartees = session.exec(select(Seance).where(Seance.statut == "ecartee")).all()
    assert {s.id for s in ecartees} == {o.seance_id for o in premiere.options}
    proposees = session.exec(select(Seance).where(Seance.statut == "proposee")).all()
    assert {s.id for s in proposees} == {o.seance_id for o in seconde.options}


def test_propose_session_salle_inconnue_sans_etat_du_jour_pose_des_questions_sans_creer(
    session: Session,
) -> None:
    """Vague 2 (#76, docs/PRODUCT.md, intention salle) : une salle inconnue sans état du jour ne
    doit PAS être créée silencieusement — le workflow renvoie 2-3 questions ciblées
    (``questions_salle``) et aucune option ; le profil sera construit à la réponse."""
    proposition = propose_session(session, gym_nom="Salle Inconnue", maintenant=MAINTENANT)

    assert proposition.gym_nom == "Salle Inconnue"
    assert len(proposition.questions_salle) == 3
    assert proposition.options == []
    # Aucune salle créée, aucune séance écrite.
    assert session.exec(select(Gym).where(Gym.nom == "Salle Inconnue")).first() is None
    assert session.exec(select(Seance).where(Seance.statut == "proposee")).first() is None


def test_propose_session_salle_inconnue_avec_etat_du_jour_cree_le_profil_pour_la_prochaine_fois(
    session: Session,
) -> None:
    """Vague 2 (#76) : avec l'état du jour (réponses aux questions), la salle est créée AVEC son
    profil persisté — il sera relu tel quel à la prochaine visite."""
    etat = {"frequentation": "pleine", "kilter_disponible": False, "sections_fermees": ["secteur A"]}
    proposition = propose_session(
        session, gym_nom="Nouvelle Salle", etat_du_jour=etat, maintenant=MAINTENANT
    )

    assert proposition.questions_salle == []
    assert len(proposition.options) > 0
    gym = session.exec(select(Gym).where(Gym.nom == "Nouvelle Salle")).one()
    assert gym.etat_du_jour == etat


def test_enregistrer_seance_realisee_ecrit_une_seance_realisee_avec_son_cr(session: Session) -> None:
    """Vague 3 (#78, intention 3) : la séance hors app est écrite « realisee » avec son CR."""
    from db.workflows.seance_realisee import enregistrer_seance_realisee

    seance = enregistrer_seance_realisee(
        session,
        date_iso="2026-12-04",
        gym_nom="Bréa",
        palier="3",
        chutes=1,
        pompe_par_serie=[6, 7],
        duree_minutes=50,
        note="gainage + volume, RAS",
        maintenant=MAINTENANT,
    )

    assert seance.statut == "realisee"
    assert seance.chutes == 1
    assert seance.pompe_par_serie == [6, 7]
    assert seance.note == "gainage + volume, RAS"
    gym = session.exec(select(Gym).where(Gym.nom == "Bréa")).one()
    assert seance.gym_id == gym.id


def test_enregistrer_seance_realisee_rejette_date_future_et_pompe_hors_bornes(session: Session) -> None:
    """Vague 3 (#78) : validations — date future et pompe > 10 → ValueError (400 côté API)."""
    import pytest as _pytest
    from db.workflows.seance_realisee import enregistrer_seance_realisee

    with _pytest.raises(ValueError, match="futur"):
        enregistrer_seance_realisee(
            session, date_iso="2027-01-01", gym_nom="Bréa", maintenant=MAINTENANT
        )
    with _pytest.raises(ValueError, match="0 à 10"):
        enregistrer_seance_realisee(
            session,
            date_iso="2026-12-04",
            gym_nom="Bréa",
            pompe_par_serie=[11],
            maintenant=MAINTENANT,
        )
