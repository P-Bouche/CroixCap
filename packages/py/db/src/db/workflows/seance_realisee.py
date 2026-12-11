"""Workflow ``enregistrer_seance_realisee`` : séance faite sans l'app, décrite en texte libre (Vague 3).

Contrat (``docs/PRODUCT.md``, intention 3) : le texte est converti en séance structurée par le chat,
**montrée pour validation avant enregistrement** — l'écriture n'a lieu qu'après confirmation par tap,
via ``POST /api/v1/seance/realisee``. Historique rétroactif en texte libre : pas d'import structuré
(décision figée). Une salle inconnue est créée ici (historique), sans état du jour.

La ``Seance`` écrite porte statut « realisee » + son CR (chutes, pompe par série, durée, note) : elle
alimente la proposition suivante (palier, récup 48 h) via les règles existantes, telles quelles.
"""

from datetime import UTC, datetime

from sqlmodel import Session, select

from ..models.cycle_module import CycleModule
from ..models.gym import Gym
from ..models.seance import Seance
from .propose_session import _module_actif


def _date_utc(date_iso: str) -> datetime:
    try:
        date = datetime.fromisoformat(date_iso)
    except ValueError as erreur:
        raise ValueError(f"Date invalide : « {date_iso} » (attendu : YYYY-MM-DD).") from erreur
    if date.tzinfo is None:
        date = date.replace(tzinfo=UTC)
    return date


def enregistrer_seance_realisee(
    session: Session,
    *,
    date_iso: str,
    gym_nom: str,
    palier: str | None = None,
    chutes: int = 0,
    pompe_par_serie: list[int] | None = None,
    duree_minutes: int | None = None,
    note: str = "",
    maintenant: datetime | None = None,
) -> Seance:
    """Écrit une ``Seance`` « realisee » à partir des champs structurés validés par Paul.

    Validations : date parsable et non future, chutes >= 0, pompe par série entre 0 et 10.
    """
    maintenant = maintenant or datetime.now(UTC)
    date = _date_utc(date_iso)
    if date > maintenant:
        raise ValueError("La date de la séance ne peut pas être dans le futur.")
    if chutes < 0:
        raise ValueError("Le nombre de chutes ne peut pas être négatif.")
    pompe = pompe_par_serie or []
    if any(p < 0 or p > 10 for p in pompe):
        raise ValueError("La pompe par série se note de 0 à 10.")

    module = _module_actif(session, maintenant)
    gym = session.exec(select(Gym).where(Gym.nom == gym_nom)).first()
    if gym is None:
        # Historique : la salle est créée sans état du jour (contrairement à la proposition du jour).
        gym = Gym(nom=gym_nom, etat_du_jour={})
        session.add(gym)
        session.flush()

    seance = Seance(
        date=date,
        statut="realisee",
        cycle_module_id=module.id,
        gym_id=gym.id,
        palier=palier,
        chutes=chutes,
        pompe_par_serie=pompe,
        duree_minutes=duree_minutes,
        note=note,
    )
    session.add(seance)
    session.commit()
    session.refresh(seance)
    return seance
