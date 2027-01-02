# CroixCap v1 — Plan d'implémentation

**Statut :** plan validé par Paul (session préparatoire, décembre 2026). Design v1 approuvé le 18 décembre 2026.
**Branche canonique :** `integration/croixcap-v1` (master à y merger, voir §2).
**Décisions actées depuis le design :** le coach est abandonné — Paul est le validateur fonctionnel unique des règles et grilles. Le ticket #41 n'est plus bloquant sur le programme du coach.

## 1. Constats sourcés (vérifiés en lecture seule)

| # | Constat | Source |
|---|---------|--------|
| 1.1 | `master` = `e88c162` (#84, isolation couche modèle) ; `integration/croixcap-v1` = `9871554` (#70, correctif web) | `git rev-parse` des deux branches |
| 1.2 | Merge-base `42dddfe` ; divergence : master 4 commits en avance, integration 55 commits en avance | `git merge-base`, `git rev-list --left-right --count` |
| 1.3 | #70 absent de master ; #84 absent d'integration — divergence réelle confirmée | `git log master..integration` / inverse |
| 1.4 | Modèle chat en dur : `MODELE_CHAT = "mistral-small-latest"` | `apps/api/src/api/chat.py:27` (appel `:204`) |
| 1.5 | Champ JSON libre `regles_progression: dict` | `packages/py/db/src/db/models/cycle_module.py:19-20` |
| 1.6 | Champ JSON libre `valeurs: dict`, `Protocole` versionné (index unique `version`) | `packages/py/db/src/db/models/protocole.py:18,24` |
| 1.7 | Moteur piloté par grille acté ; 4 familles et leurs mesures | `docs/PRODUCT.md:49,65-68,73` |
| 1.8 | Échelle d'effort 5 niveaux ; pompe 0-10 | `docs/PRODUCT.md:103,65-66` |
| 1.9 | Ticket #10 (vérif de bout en bout) OPEN ; #41 OPEN (plus bloquant coach) | `gh issue view 10/41` |
| 1.10 | 9 migrations Alembic existantes | `packages/py/db/src/db/migrations/versions/` |
| 1.11 | Workflow repo : pas de commit direct sur master, branches `feat/<sujet>`, PR obligatoire, commits conventionnels | `AGENTS.md` |

## 2. Stratégie Git (validée, à exécuter)

1. Merger `master` dans `integration/croixcap-v1` (apport #84 + docs #73/#21/#14). Conflits connus à résoudre en préservant les deux côtés : `apps/api/src/api/chat.py`, `apps/web/src/root-screens/croixcap.tsx`, `apps/web/src/root-screens/croixcap.test.tsx`.
2. Branches de travail v1 en `feat/<sujet>` depuis la branche canonique.
3. Rien sur `master` pendant le prototype.

## 3. Lots et tâches incrémentales (TDD)

- **Lot 1 — Socle commun :** contrats typés par famille (union discriminée TS + Zod côté web, DTO Pydantic côté API) ; migration Alembic unique (tables cycle, grille_version, proposition à clé stable, validations/corrections) sans toucher aux champs JSON libres, passés derrière schémas validés. Tests : `packages/py/db/tests/test_migration_set.py`, `apps/api/tests/test_routes.py`, `test_chat.py` (aucune écriture LLM directe).
- **Lot 2 — Moteur de grilles + formulaire mobile :** formulaire généré depuis la version de grille (fatigue 5 niveaux, pompe 0-10 si la grille la demande) ; aucune branche « si resi » dans le code commun. Tests de rendu par grille.
- **Lot 3 — Verticale resi :** grille resi versionnée validée par Paul (4x4, pompe, 48 h = constantes de cette grille) ; proposition déterministe à clé stable ; saisie + CR brut ; progression/adaptation par règles explicites confirmées ; historique. Tests : `test_adaptation.py`, `test_seance.py`.
- **Lot 4 — Trois autres familles** (force max, puissance, aérobie/continuité) : une grille validée chacune, activée en mode guidé seulement après validation, tests de bout en bout identiques.
- **Lot 5 — Transitions, chat lecture, sources :** un seul cycle actif, pause/reprise explicites ; chat lit un snapshot validé, zéro écriture directe ; source/confiance/limites/version affichées par règle.
- **Lot 6 — Recette mobile + déploiement privé :** parcours complet en local puis en ligne (réservé à Paul) ; chronométrage réel du critère < 30 s.

## 4. Estimations (hypothèses, délai extensible)

Socle 10-14 h ; moteur de grilles 8-12 h ; verticale resi 8-10 h ; autres familles 18-24 h ; transitions 6-8 h ; recette/déploiement 4-6 h. **Total ~44-74 h** hors validation des grilles par Paul. Aucune date de livraison complète promise.

## 5. Harnais de développement

Chaque modification de code passe par de **vrais sous-agents** développeur / testeur / reviewer (instanciés via Vibe CLI, jamais simulés). Testeur : diff + critères, tests réels. Reviewer : diff + commandes + résultats réels, verdict APPROVED/REJECTED. REJECTED → retour développeur. Tâche suivante seulement après APPROVED + validation explicite de Paul. Si le mécanisme de sous-agent manque dans l'outil utilisé : arrêter et signaler.

**Banc de modèles** (séparé, aucun changement de défaut) : Mistral 5 Flash et Mistral 5 Nano comparés à Mistral Large 4 et GLM 5.3, par rôle, à tâches/outils/consignes/périmètre identiques ; métriques : réussite, respect des interfaces, défauts, latence, tokens, coût.

## 6. Sujet séparé : `AI_CHAT_MODEL`

Remplacer le `MODELE_CHAT` en dur (`apps/api/src/api/chat.py:27`) par une variable d'environnement `AI_CHAT_MODEL` avec repli sur `mistral-small-latest`. Sujet applicatif, distinct du banc des sous-agents.

## 7. Hors périmètre v1 (rappel du design)

Radar/macro auto, multi-cycles actifs, technique/mental/tactique en cycles guidés, carnet de croix/Oblyk, PWA/WebLLM, multi-utilisateur, réécriture de stack — voir design v1 §3.
