# Récap formation — CroixCap

Les 8 concepts du plan de formation (`docs/2026-12-04-app-escalade-plan.md`, tâche 8), chacun incarné dans ce repo. L'app est hybride : une base structurée + des workflows de décision + une UI mobile-first conversationnelle (`docs/PRODUCT.md`).

## 1. Schéma de données = contrat

Le schéma n'est pas un détail d'implémentation : c'est le contrat que toutes les couches consomment. Chaque entité du design (Profile, Gym, SessionBlock, ExerciseDB, CycleModule, PlanMacro, Seance, Ticklist, Sync) est une table SQLModel, et les migrations versionnent tout changement. Séparer `Seance` (l'événement) de `CycleModule` (la règle) évite le gros objet monolithique.
→ `packages/py/db/src/db/models/` (contrat), `packages/py/db/src/db/migrations/versions/` (historique), test : `packages/py/db/tests/test_croixcap_schema.py`

## 2. État initial d'un programme

Comme l'initialisation d'un système embarqué avant sa boucle principale : on distingue les données stables, saisies une fois (profil, salles, module resi, plan macro, exercices de référence), des données variables (séances, carnet de croix, synchro) laissées vides. Le seed est idempotent : une base déjà remplie n'est jamais écrasée.
→ `packages/py/db/src/db/seed.py`, test : `packages/py/db/tests/test_croixcap_seed.py`

## 3. Workflow = orchestration de décisions

Un workflow enchaîne des étapes qui lisent l'état en base plutôt que de le recevoir en paramètre : état du cycle + plan macro + contexte de la salle du jour → 2-3 propositions de séance écrites dans `Seance`. C'est la même idée qu'une `CompletableFuture` qui enchaîne des étapes async, appliquée à des décisions métier.
→ `packages/py/db/src/db/workflows/propose_session.py` (aussi `adapt_session.py`, `seance_realisee.py`), tests : `packages/py/db/tests/test_propose_session.py`, `test_adapt_session.py`

## 4. Moteur de règles

Les règles du protocole ne vivent ni dans l'UI ni dans le LLM : elles sont encodées telles quelles dans le code du workflow d'adaptation (chute en série 1-2 = redescente d'un palier, pompe ≥ 8/10 = repos allongé, calibrage sur les bleus jamais les rouges, une seule variable change à la fois). Un blocage déclaré en direct produit 2-3 substitutions conformes, et le choix est enregistré dans la séance.
→ `packages/py/db/src/db/workflows/adapt_session.py`, règles du cycle : `packages/py/db/src/db/models/cycle_module.py`

## 5. Automate à états finis

Le cycle 4x4 se modélise comme un automate fini plutôt qu'une suite de « si » : palier 1 → sans chute → palier 2 → … → complet, et chute en série 1-2 → palier −1. La `Seance` a elle-même un cycle de vie fini (`proposee | choisie | ecartee | realisee`). Un automate rend les transitions impossibles à oublier et testables une par une.
→ transitions de palier : `packages/py/db/src/db/workflows/propose_session.py` (`_palier_propose`) ; statuts de séance : `packages/py/db/src/db/models/seance.py` + migration `7c1e4a9b2d83_statuts_choisie_ecartee_seance.py`

## 6. Planification = graphe de dépendances

Le plan macro n'est pas une liste figée : c'est un graphe où chaque module dépend du précédent et du diagnostic (radar re-noté en fin de cycle avant de choisir le suivant). Les jalons (lundis coach, sorties falaise) et l'objectif daté bornent le graphe ; la fin d'un bloc est une date, jamais un ressenti.
→ `packages/py/db/src/db/models/plan_macro.py`

## 7. Intégration externe = adaptateur

On n'appelle jamais une API externe directement depuis l'UI ou le cœur : un adaptateur dédié traduit le carnet de croix interne vers le protocole du service (push Oblyk, export manuel 8a.nu), comme un driver embarqué. L'état de synchro (service, mode, dernier essai, statut) est lui-même une table, pour ne jamais perdre la trace d'un échec.
→ `packages/py/db/src/db/models/sync.py`, `packages/py/db/src/db/accessors/sync.py`, test : `packages/py/db/tests/test_sync_engine.py`, client web : `apps/web/src/api/sync.ts`

## 8. UI hybride

L'interface est hybride par conception : la carte « prochaine séance » porte l'état (données vérifiables, éditables en un geste), le champ texte porte le raisonnement et traite les 4 intentions (forme, salle, séance hors app, CR en cours). Chaque effet est visible, réversible, et jamais appliquée tacitement : le texte modifie, la carte enregistre.
→ `apps/web/src/root-screens/croixcap.tsx`, `apps/web/src/routes/index.tsx`, couche chat : `apps/web/src/chat.ts`
