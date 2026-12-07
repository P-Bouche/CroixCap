"""Accessors de ``profile`` : le profil de Paul, édité en place (mono-utilisateur v1, ADR 0003),
et la vue d'ensemble du cycle pour l'écran « Cycle & plan macro » (ticket #36).

``Profile.attentes_lundis`` n'existe plus (ADR 0003) : les revues du lundi coach vivent comme
jalons dans ``PlanMacro``.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlmodel import Session, select

from ..models.cycle_module import CycleModule
from ..models.plan_macro import PlanMacro
from ..models.profile import Profile
from ..workflows.propose_session import seance_du_jour

DOMAINES_RADAR = frozenset({"Physique", "Technique", "Tactique", "Mental"})
NOMBRE_AXES_RADAR = 15


def valider_radar(radar: dict[str, Any]) -> None:
    """Le radar du coach : exactement 4 domaines, 15 axes notés 0-5 — toute autre forme est refusée."""
    if set(radar) != DOMAINES_RADAR:
        raise ValueError(f"le radar doit couvrir exactement les 4 domaines {sorted(DOMAINES_RADAR)}")
    axes = [note for domaine in radar.values() for note in domaine.values()]
    if len(axes) != NOMBRE_AXES_RADAR:
        raise ValueError(f"le radar compte 15 axes, pas {len(axes)}")
    if not all(isinstance(note, int) and not isinstance(note, bool) and 0 <= note <= 5 for note in axes):
        raise ValueError("chaque axe du radar est un entier noté de 0 à 5")


def lire_profil(session: Session) -> Profile:
    """Le seul ``Profile`` (mono-utilisateur v1) ; ``ValueError`` si le seed n'a pas tourné."""
    profil = session.exec(select(Profile).order_by(Profile.id)).first()
    if profil is None:
        raise ValueError("Aucun Profile enregistré — le seed doit d'abord être appliqué.")
    return profil


def maj_profil(
    session: Session,
    *,
    objectif_principal: str,
    objectifs_secondaires: list[str],
    n_max: str,
    n_a_vue: str,
    radar: dict[str, Any],
    plus: str,
    moins: str,
) -> Profile:
    """Met à jour le ``Profile`` existant en place — jamais de création (ADR 0003).

    Le radar est validé avant toute écriture : un radar mal formé ne touche à rien.
    """
    valider_radar(radar)
    profil = lire_profil(session)
    profil.objectif_principal = objectif_principal
    profil.objectifs_secondaires = objectifs_secondaires
    profil.n_max = n_max
    profil.n_a_vue = n_a_vue
    profil.radar = radar
    profil.plus = plus
    profil.moins = moins
    session.add(profil)
    session.commit()
    session.refresh(profil)
    return profil


@dataclass(frozen=True)
class VueCycle:
    """Ce que l'écran « Cycle & plan macro » liste : module actif, plan macro, badge du cycle."""

    module: CycleModule
    plan: PlanMacro | None
    palier_propose: str
    recuperation_restante_minutes: int
    repos_allonge: bool


def _plan_actif(session: Session, maintenant: datetime) -> PlanMacro | None:
    """Le plan macro couvrant aujourd'hui, sinon le plus récent (même règle que le workflow)."""
    plan = session.exec(
        select(PlanMacro)
        .where(PlanMacro.date_debut <= maintenant.date(), PlanMacro.date_fin >= maintenant.date())
        .order_by(PlanMacro.date_debut.desc())
    ).first()
    if plan is None:
        plan = session.exec(select(PlanMacro).order_by(PlanMacro.date_debut.desc())).first()
    return plan


def _module_actif(session: Session, maintenant: datetime) -> CycleModule:
    # Même règle que propose_session : premier module du plan actif, repli sur le module le plus récent.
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


def vue_cycle(session: Session, maintenant: datetime | None = None) -> VueCycle:
    """Module actif + plan macro + badge du cycle (palier proposé, récup restante, repos allongé).

    Le badge (palier proposé, récup, repos allongé) est celui du workflow ``seance_du_jour``,
    réutilisé tel quel : une seule source pour les règles du cycle.
    """
    maintenant = maintenant or datetime.now(UTC)
    module = _module_actif(session, maintenant)
    badge = seance_du_jour(session, maintenant)
    return VueCycle(
        module=module,
        plan=_plan_actif(session, maintenant),
        palier_propose=badge.palier_propose,
        recuperation_restante_minutes=badge.recuperation_restante_minutes,
        repos_allonge=badge.repos_allonge,
    )
