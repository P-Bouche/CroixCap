"""Workflow ``end_of_cycle_review`` : fin de cycle → re-scoring obligatoire du radar → module suivant.

Contrat (``docs/2026-12-04-app-escalade-design.md``, « Fin de cycle » ; ``docs/PRODUCT.md``, le bloc
= 6 semaines avec une dominante prioritaire) : quand le plan macro actif atteint sa ``date_fin``, le
cycle est terminé. La transition vers le cycle suivant est **bloquée tant que le radar n'a pas été
re-neté** (15 axes, 4 domaines, 0-5 — même validation que ``accessors.profile.valider_radar``). Le
module suivant recommandé (force, technique, mental…) s'appuie sur l'évolution du radar entre
l'ancien et le nouveau scoring : le domaine le plus dégradé gagne. Un nouveau ``PlanMacro`` (bloc
de 6 semaines) + un ``CycleModule`` au palier 1 sont écrits.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlmodel import Session

from ..accessors.profile import DOMAINES_RADAR, lire_profil, valider_radar
from ..models.cycle_module import CycleModule
from ..models.plan_macro import PlanMacro
from .propose_session import _plan_actif, fin_de_cycle

DUREE_BLOC_JOURS = 42  # un bloc = 6 semaines (docs/PRODUCT.md)

# Domaine radar le plus faible → dominante prioritaire du bloc suivant.
MODULE_PAR_DOMAINE: dict[str, str] = {
    "Physique": "force",
    "Technique": "technique",
    "Tactique": "technique",
    "Mental": "mental",
}


@dataclass(frozen=True)
class RevueFinDeCycle:
    """Le résultat de la revue de fin de cycle."""

    cycle_termine: bool
    module_suivant: str | None  # None tant que le radar n'a pas été re-neté
    nom_plan_suivant: str | None


def cycle_termine(session: Session, maintenant: datetime | None = None) -> bool:
    """La fin de cycle est détectée quand le plan macro actif atteint sa ``date_fin``."""
    maintenant = maintenant or datetime.now(UTC)
    return fin_de_cycle(session, maintenant)


def _moyenne_domaine(radar: dict[str, Any], domaine: str) -> float:
    return sum(radar[domaine].values()) / len(radar[domaine])


def recommander_module_suivant(
    ancien_radar: dict[str, Any], nouveau_radar: dict[str, Any]
) -> str:
    """Le module suivant selon l'évolution du radar : le domaine dont la moyenne baisse le plus
    (départage : la moyenne la plus basse du nouveau radar, puis l'ordre canonique des domaines)."""
    domaines = sorted(DOMAINES_RADAR)
    domaine_cible = min(
        domaines,
        key=lambda d: (
            _moyenne_domaine(nouveau_radar, d) - _moyenne_domaine(ancien_radar, d),
            _moyenne_domaine(nouveau_radar, d),
            domaines.index(d),
        ),
    )
    return MODULE_PAR_DOMAINE[domaine_cible]


def terminer_cycle(
    session: Session,
    *,
    radar: dict[str, Any] | None,
    maintenant: datetime | None = None,
) -> RevueFinDeCycle:
    """Transition de cycle : re-note le radar (OBLIGATOIRE), recommande le module suivant selon
    l'évolution du radar, écrit le nouveau ``PlanMacro`` + ``CycleModule``.

    Bloquée sans radar re-neté : ``ValueError``, rien n'est écrit.
    """
    maintenant = maintenant or datetime.now(UTC)
    if radar is None:
        raise ValueError(
            "Re-scoring du radar obligatoire pour terminer le cycle (15 axes, 4 domaines, notés 0-5)."
        )
    valider_radar(radar)
    plan = _plan_actif(session, maintenant)
    if plan is None or plan.date_fin > maintenant.date():
        fin = plan.date_fin.isoformat() if plan is not None else "inconnue"
        raise ValueError(f"Le cycle n'est pas terminé (date de fin du plan actif : {fin}).")

    profil = lire_profil(session)
    module_suivant = recommander_module_suivant(profil.radar, radar)
    profil.radar = radar
    session.add(profil)

    date_debut = plan.date_fin + timedelta(days=1)
    date_fin = date_debut + timedelta(days=DUREE_BLOC_JOURS)
    plan_suivant = PlanMacro(
        nom=f"Bloc {module_suivant} {date_debut.isoformat()} → {date_fin.isoformat()}",
        date_debut=date_debut,
        date_fin=date_fin,
        objectifs=[
            f"Dominante prioritaire recommandée d'après l'évolution du radar : {module_suivant}."
        ],
    )
    session.add(plan_suivant)
    session.flush()
    session.add(
        CycleModule(
            nom=module_suivant,
            description=f"Module recommandé en fin de cycle précédent (évolution du radar).",
            plan_macro_id=plan_suivant.id,
            palier_actuel="1",
        )
    )
    session.commit()
    return RevueFinDeCycle(
        cycle_termine=True,
        module_suivant=module_suivant,
        nom_plan_suivant=plan_suivant.nom,
    )
