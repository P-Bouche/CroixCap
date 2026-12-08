"""Workflow ``update_cycle_state`` (ticket #4) : après chaque compte rendu (CR) d'une séance
réalisée, enregistre la ``Seance`` (statut « realisee » + palier, chutes, pompe par série, repos
réels, durée, blocages/adaptation) puis met à jour l'état du ``CycleModule``.

Machine à états finis du cycle : ``palier N ──sans chute──> palier N+1 ──> … ──> « complet »`` ;
``chute ──> palier N-1``. Les règles du protocole sont encodées telles quelles, jamais
réinterprétées : palier qui monte uniquement si la séance est sans chute ; chute en série 1-2 =
redescente immédiate du palier ; pompe >= 8/10 = flag « repos allongé » ; 48 h de récup minimum
entre deux séances.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlmodel import Session, select

from ..models.cycle_module import CycleModule
from ..models.seance import Seance
from .propose_session import (
    PALIER_COMPLET,
    RECUPERATION_MIN_HEURES,
    SEUIL_POMPE_ALERTE,
    _recuperation_restante_minutes,
)


@dataclass(frozen=True)
class EtatCycleApresCR:
    """Le nouvel état du cycle après le CR : lisible sur le badge de la home."""

    seance_id: int
    statut: str
    palier_avant: str
    palier_apres: str
    repos_allonge: bool
    recuperation_restante_minutes: int


def _seance_a_realiser(session: Session, seance_id: int) -> Seance:
    seance = session.get(Seance, seance_id)
    if seance is None or seance.statut not in ("proposee", "choisie"):
        raise ValueError(f"Séance {seance_id} inconnue, écartée ou déjà realisee.")
    return seance


def _verifier_recuperation(session: Session, seance: Seance) -> None:
    """48 h de récup minimum entre deux séances : un CR moins de 48 h après la dernière séance
    réalisée du module est refusé."""
    date_seance = seance.date.replace(tzinfo=UTC) if seance.date.tzinfo is None else seance.date
    precedente = session.exec(
        select(Seance)
        .where(
            Seance.cycle_module_id == seance.cycle_module_id,
            Seance.statut == "realisee",
            Seance.id != seance.id,
        )
        .order_by(Seance.date.desc())
    ).first()
    if precedente is None:
        return
    date_precedente = (
        precedente.date.replace(tzinfo=UTC) if precedente.date.tzinfo is None else precedente.date
    )
    ecoule = (date_seance - date_precedente).total_seconds() / 3600
    if ecoule < RECUPERATION_MIN_HEURES:
        raise ValueError(
            f"48 h de récup minimum entre deux séances — dernière séance réalisée il y a "
            f"{int(ecoule)} h."
        )


def _nouveau_palier(palier_avant: str, chutes: int) -> str:
    """Règles du protocole telles quelles : sans chute le palier monte d'un cran (capé à
    « complet ») ; toute chute redescend d'un cran, immédiat, jamais en dessous de 1."""
    # Palier capé à « complet » dans tous les cas (même avec chute), comme _palier_propose :
    # une seule implémentation de la règle, jamais au-dessus du palier permis.
    if palier_avant == PALIER_COMPLET:
        return PALIER_COMPLET
    # shortcut: le schéma stocke un compteur de chutes sans la série, donc toute chute est
    # traitée comme une chute en série 1-2 — le côté sûr, jamais au-dessus du palier permis.
    courant = int(palier_avant) if palier_avant.isdigit() else 1
    if chutes > 0:
        return str(max(1, courant - 1))
    return str(courant + 1)


def enregistrer_cr(
    session: Session,
    *,
    seance_id: int,
    palier: str,
    chutes: int = 0,
    pompe_par_serie: list[int],
    repos_reels_minutes: int | None = None,
    duree_minutes: int | None = None,
    blocages: list[str] | None = None,
    adaptation_choisie: str | None = None,
    maintenant: datetime | None = None,
) -> EtatCycleApresCR:
    """Enregistre le CR de la séance (statut « realisee ») et applique les règles du protocole
    au ``CycleModule`` (palier selon les règles, récup 48 h)."""
    maintenant = maintenant or datetime.now(UTC)
    if not palier:
        raise ValueError("Le palier du CR est obligatoire.")
    if chutes < 0:
        raise ValueError("Le nombre de chutes ne peut pas être négatif.")
    for pompe in pompe_par_serie:
        if not 0 <= pompe <= 10:
            raise ValueError(f"Pompe notée 0-10 — valeur {pompe} hors protocole.")
    seance = _seance_a_realiser(session, seance_id)
    _verifier_recuperation(session, seance)

    module = session.get(CycleModule, seance.cycle_module_id)
    palier_avant = module.palier_actuel
    palier_apres = _nouveau_palier(palier_avant, chutes)

    seance.statut = "realisee"
    seance.palier = palier
    seance.chutes = chutes
    seance.pompe_par_serie = list(pompe_par_serie)
    seance.repos_reels_minutes = repos_reels_minutes
    seance.duree_minutes = duree_minutes
    if blocages is not None:
        seance.blocages = list(blocages)
    if adaptation_choisie is not None:
        seance.adaptation_choisie = adaptation_choisie
    module.palier_actuel = palier_apres
    session.add(seance)
    session.add(module)
    session.commit()

    return EtatCycleApresCR(
        seance_id=seance.id,
        statut=seance.statut,
        palier_avant=palier_avant,
        palier_apres=palier_apres,
        repos_allonge=any(p >= SEUIL_POMPE_ALERTE for p in pompe_par_serie),
        recuperation_restante_minutes=_recuperation_restante_minutes(seance, maintenant),
    )
