"""Le workflow ``update_cycle_state`` (ticket #4), vérifié sur une base SQLite en mémoire seedée.

Seam testé : ``db.workflows.update_cycle_state.enregistrer_cr``. Après chaque compte rendu (CR)
d'une séance réalisée, le workflow met à jour la ``Seance`` (statut « realisee » + champs du CR)
puis l'état du ``CycleModule``, en appliquant les règles du protocole telles quelles :
palier qui monte uniquement si la séance est sans chute ; chute en série 1-2 = redescente
immédiate du palier ; pompe >= 8/10 = flag « repos allongé » ; 48 h de récup minimum entre deux
séances.
"""

from datetime import UTC, datetime, timedelta

import pytest
from db.models.cycle_module import CycleModule
from db.models.gym import Gym
from db.models.seance import Seance
from db.seed import seed
from db.workflows.propose_session import choisir_seance, propose_session
from db.workflows.update_cycle_state import enregistrer_cr
from sqlalchemy import create_engine
from sqlmodel import Session, select

MAINTENANT = datetime(2026, 12, 5, 18, 0, tzinfo=UTC)


@pytest.fixture
def session() -> Session:
    engine = create_engine("sqlite://")
    from db import metadata

    metadata.create_all(engine)
    with Session(engine) as session:
        seed(session)
        yield session


def _seance_choisie_du_jour(session: Session) -> Seance:
    """Une séance du jour au statut « choisie » (propose_session + choisir_seance)."""
    proposition = propose_session(session, maintenant=MAINTENANT)
    choisir_seance(session, proposition.options[0].seance_id)
    return session.get(Seance, proposition.options[0].seance_id)


def _module_resi(session: Session) -> CycleModule:
    return session.exec(select(CycleModule).where(CycleModule.nom == "resi")).one()


def test_cr_sans_chute_fait_monter_le_palier_d_un_cran(session: Session) -> None:
    """Ticket #4, critère « palier monte uniquement si la séance est sans chute » : CR palier 1,
    0 chute → palier_actuel 1 → 2, séance passée « realisee » avec les champs du CR."""
    seance = _seance_choisie_du_jour(session)

    etat = enregistrer_cr(
        session,
        seance_id=seance.id,
        palier="1",
        chutes=0,
        pompe_par_serie=[5, 6, 5, 4],
        repos_reels_minutes=180,
        duree_minutes=60,
        maintenant=MAINTENANT,
    )

    assert etat.palier_avant == "1"
    assert etat.palier_apres == "2"
    assert etat.statut == "realisee"
    assert _module_resi(session).palier_actuel == "2"
    relue = session.get(Seance, seance.id)
    assert relue.statut == "realisee"
    assert relue.palier == "1"
    assert relue.chutes == 0
    assert relue.pompe_par_serie == [5, 6, 5, 4]
    assert relue.repos_reels_minutes == 180
    assert relue.duree_minutes == 60


def test_cr_avec_chute_redescend_le_palier_immediatement(session: Session) -> None:
    """Ticket #4, critère « chute en série 1-2 = redescente immédiate du palier » : CR avec 1
    chute depuis le palier 3 → palier_actuel 3 → 2, jamais au-dessus."""
    module = _module_resi(session)
    module.palier_actuel = "3"
    session.add(module)
    session.commit()
    seance = _seance_choisie_du_jour(session)

    etat = enregistrer_cr(
        session,
        seance_id=seance.id,
        palier="3",
        chutes=1,
        pompe_par_serie=[6, 7, 5, 5],
        maintenant=MAINTENANT,
    )

    assert etat.palier_avant == "3"
    assert etat.palier_apres == "2"
    assert _module_resi(session).palier_actuel == "2"


def test_cr_avec_chute_ne_fait_pas_monter_le_palier(session: Session) -> None:
    """Ticket #4, garde-fou : même avec des pompes basses, une chute bloque la montée."""
    seance = _seance_choisie_du_jour(session)

    etat = enregistrer_cr(
        session,
        seance_id=seance.id,
        palier="1",
        chutes=2,
        pompe_par_serie=[3, 3, 3, 3],
        maintenant=MAINTENANT,
    )

    assert etat.palier_apres == "1"  # max(1, 1 - 1), jamais de montée


def test_cr_avec_pompe_a_8_sur_10_flag_repos_allonge(session: Session) -> None:
    """Ticket #4, critère « pompe ≥ 8/10 = flag repos allongé » : une série à 8/10 déclenche le
    flag ; à 7/10 non."""
    seance = _seance_choisie_du_jour(session)

    etat = enregistrer_cr(
        session,
        seance_id=seance.id,
        palier="1",
        chutes=0,
        pompe_par_serie=[6, 8, 7, 6],
        maintenant=MAINTENANT,
    )

    assert etat.repos_allonge is True


def test_cr_avec_pompe_a_7_sur_10_ne_flague_pas_repos_allonge(session: Session) -> None:
    """Ticket #4, garde-fou du seuil : pompe max 7/10 → pas de repos allongé."""
    seance = _seance_choisie_du_jour(session)

    etat = enregistrer_cr(
        session,
        seance_id=seance.id,
        palier="1",
        chutes=0,
        pompe_par_serie=[6, 7, 7, 6],
        maintenant=MAINTENANT,
    )

    assert etat.repos_allonge is False


def test_deuxieme_cr_moins_de_48_h_apres_le_premier_est_refuse(session: Session) -> None:
    """Ticket #4, critère « 48 h de récup min entre deux séances » : un CR enregistré 12 h après
    la dernière séance réalisée est refusé (le protocole s'applique tel quel)."""
    premiere = _seance_choisie_du_jour(session)
    enregistrer_cr(
        session,
        seance_id=premiere.id,
        palier="1",
        chutes=0,
        pompe_par_serie=[5, 5, 5, 5],
        maintenant=MAINTENANT,
    )
    gym = session.exec(select(Gym).where(Gym.nom == "BlocParty")).one()
    module = _module_resi(session)
    seconde = Seance(
        date=MAINTENANT + timedelta(hours=12),
        statut="choisie",
        cycle_module_id=module.id,
        gym_id=gym.id,
        palier="2",
    )
    session.add(seconde)
    session.commit()

    with pytest.raises(ValueError, match="48 h"):
        enregistrer_cr(
            session,
            seance_id=seconde.id,
            palier="2",
            chutes=0,
            pompe_par_serie=[5, 5, 5, 5],
            maintenant=MAINTENANT + timedelta(hours=12),
        )
    # La séance refusée n'est pas passée « realisee ».
    assert session.get(Seance, seconde.id).statut == "choisie"


def test_deuxieme_cr_48_h_apres_le_premier_est_accepte(session: Session) -> None:
    """Ticket #4, garde-fou : à 48 h pile, la récup est faite, le CR passe."""
    premiere = _seance_choisie_du_jour(session)
    enregistrer_cr(
        session,
        seance_id=premiere.id,
        palier="1",
        chutes=0,
        pompe_par_serie=[5, 5, 5, 5],
        maintenant=MAINTENANT,
    )
    gym = session.exec(select(Gym).where(Gym.nom == "BlocParty")).one()
    module = _module_resi(session)
    seconde = Seance(
        date=MAINTENANT + timedelta(hours=48),
        statut="choisie",
        cycle_module_id=module.id,
        gym_id=gym.id,
        palier="2",
    )
    session.add(seconde)
    session.commit()

    etat = enregistrer_cr(
        session,
        seance_id=seconde.id,
        palier="2",
        chutes=0,
        pompe_par_serie=[5, 5, 5, 5],
        maintenant=MAINTENANT + timedelta(hours=48),
    )

    assert etat.statut == "realisee"
    assert etat.palier_apres == "3"  # la première séance (sans chute) avait fait monter à 2


def test_cr_apres_48_h_de_recup_indique_la_recuperation_restante(session: Session) -> None:
    """Ticket #4 : après le CR, la récup due est lisible — 48 h comptées depuis la séance
    réalisée (ici le CR est saisi 6 h après la séance : il reste 42 h)."""
    seance = _seance_choisie_du_jour(session)

    etat = enregistrer_cr(
        session,
        seance_id=seance.id,
        palier="1",
        chutes=0,
        pompe_par_serie=[5, 5, 5, 5],
        maintenant=MAINTENANT + timedelta(hours=6),
    )

    assert etat.recuperation_restante_minutes == 42 * 60


def test_cr_sur_seance_inconnue_est_refuse(session: Session) -> None:
    """Ticket #4, scénario qui casse : ``seance_id`` inexistant → ValueError, pas de 500."""
    with pytest.raises(ValueError, match="9999"):
        enregistrer_cr(
            session,
            seance_id=9999,
            palier="1",
            chutes=0,
            pompe_par_serie=[5, 5, 5, 5],
            maintenant=MAINTENANT,
        )


def test_cr_sur_seance_deja_realisee_est_refuse(session: Session) -> None:
    """Ticket #4, scénario qui casse : un second CR sur la même séance est refusé — le palier
    ne doit pas monter/descendre deux fois pour une seule séance."""
    seance = _seance_choisie_du_jour(session)
    enregistrer_cr(
        session,
        seance_id=seance.id,
        palier="1",
        chutes=0,
        pompe_par_serie=[5, 5, 5, 5],
        maintenant=MAINTENANT,
    )

    with pytest.raises(ValueError, match="realisee"):
        enregistrer_cr(
            session,
            seance_id=seance.id,
            palier="1",
            chutes=0,
            pompe_par_serie=[5, 5, 5, 5],
            maintenant=MAINTENANT,
        )
    assert _module_resi(session).palier_actuel == "2"  # inchangé


def test_cr_avec_pompe_hors_0_10_est_refuse(session: Session) -> None:
    """Ticket #4, scénario qui casse : la pompe est notée 0-10, 11 est hors protocole → refus."""
    seance = _seance_choisie_du_jour(session)

    with pytest.raises(ValueError, match="0-10"):
        enregistrer_cr(
            session,
            seance_id=seance.id,
            palier="1",
            chutes=0,
            pompe_par_serie=[5, 11, 5, 5],
            maintenant=MAINTENANT,
        )
    assert session.get(Seance, seance.id).statut == "choisie"


def test_cr_enregistre_blocages_et_adaptation_choisie(session: Session) -> None:
    """Ticket #4 : le CR porte aussi les blocages déclarés et l'adaptation choisie."""
    seance = _seance_choisie_du_jour(session)

    enregistrer_cr(
        session,
        seance_id=seance.id,
        palier="1",
        chutes=0,
        pompe_par_serie=[5, 5, 5, 5],
        blocages=["kilter_indisponible"],
        adaptation_choisie="Séance sans Kilter",
        maintenant=MAINTENANT,
    )

    relue = session.get(Seance, seance.id)
    assert relue.blocages == ["kilter_indisponible"]
    assert relue.adaptation_choisie == "Séance sans Kilter"


def test_cr_au_palier_complet_sans_chute_reste_complet(session: Session) -> None:
    """Ticket #4, garde-fou : le palier est capé à « complet », il ne monte pas au-delà."""
    module = _module_resi(session)
    module.palier_actuel = "complet"
    session.add(module)
    session.commit()
    seance = _seance_choisie_du_jour(session)

    etat = enregistrer_cr(
        session,
        seance_id=seance.id,
        palier="complet",
        chutes=0,
        pompe_par_serie=[5, 5, 5, 5],
        maintenant=MAINTENANT,
    )

    assert etat.palier_apres == "complet"


def test_cr_au_palier_complet_avec_chute_reste_complet(session: Session) -> None:
    """Revue PR #71 : « complet » est un cap dans tous les cas, comme _palier_propose —
    une chute à « complet » ne fait pas retomber le palier à 1."""
    module = _module_resi(session)
    module.palier_actuel = "complet"
    session.add(module)
    session.commit()
    seance = _seance_choisie_du_jour(session)

    etat = enregistrer_cr(
        session,
        seance_id=seance.id,
        palier="complet",
        chutes=2,
        pompe_par_serie=[5, 5, 5, 5],
        maintenant=MAINTENANT,
    )

    assert etat.palier_apres == "complet"
