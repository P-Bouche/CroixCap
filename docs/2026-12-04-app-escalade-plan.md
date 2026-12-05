# Plan d'implémentation — App perso d'entraînement escalade (Vibe Studio)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Construire dans Vibe Studio une app personnelle qui suit les séances d'escalade de Paul (CR < 30 s), propose la séance du jour avec options, l'adapte en direct selon le contexte de la salle, planifie le long terme (plan macro + cycles), et tient un carnet de croix synchronisé avec Oblyk.

**Architecture:** Approche hybride (choisie et approuvée) : une app Vibe Studio avec base de données structurée (Profile, Gym, SessionBlock, ExerciseDB, CycleModule, PlanMacro, Seance, Ticklist, Sync) + UI mobile-first, et des workflows/agent pour les décisions (proposition de séance, adaptation, choix du prochain module). Les propositions d'exercices viennent de l'agent, ancré sur ExerciseDB.

**Tech Stack:** scaffoldé par `mistral init <app> --preset app` : frontend web en `apps/web` (React/TanStack Start + TypeScript), API Python (FastAPI) en `apps/api`, worker Mistral Workflows en `apps/worker`, base Postgres. Dev local : `mistral dev` (Docker requis pour la DB, `MISTRAL_API_KEY` dans le `.env` du scaffold). Déploiement : `mistral deploy` (login navigateur requis, Dockerfiles committés, secrets à renseigner dans Studio). + API Oblyk ([oblyk-api](https://github.com/oblyk/oblyk-api)) pour la synchro, export manuel 8a.nu en v1. Interface en français. Le scaffold est un repo git ordinaire : les skills Matt Pocock (setup, to-tickets, triage…) s'y appliquent tels quels.

**Spec:** `docs/superpowers/specs/2026-12-04-app-escalade-design.md` (approuvé par Paul le 2026-12-04)

## Exécution (choisie par Paul : skills Matt Pocock, côté Code / VSCode CLI)

Paul exécute ce projet avec les skills Matt Pocock, dans Code ou VSCode CLI :

0. **Scaffolder l'app avec la CLI Mistral** : `mistral login`, puis `mistral init croixcap --preset app`. L'app s'appelle **CroixCap** (croix du carnet + cap du plan macro). Le CLI crée le repo git (frontend `apps/web`, API Python `apps/api`, worker `apps/worker`, Postgres) et commit le scaffold. Ouvrir ce repo dans Code / VSCode CLI. Prérequis pour `mistral dev` : Docker lancé et `MISTRAL_API_KEY` renseigné dans le `.env` généré.
1. **`setup-matt-pocock-skills`** une fois dans le repo : choisit le tracker d'issues (GitHub par défaut via `gh`, GitLab via `glab`, ou markdown local sous `.scratch/` pour un projet solo sans remote), pose les labels de triage (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`) et le layout des docs de domaine (`GLOSSARY.md` + `docs/adr/`).
2. **Placer les fichiers** dans le repo : design → `docs/superpowers/specs/2026-12-04-app-escalade-design.md`, plan → `docs/superpowers/plans/2026-12-04-app-escalade-plan.md`.
3. **`to-tickets`** sur le design + ce plan : découpe en tickets *tracer-bullet verticaux* publiés sur le tracker, avec arêtes de blocage et label `ready-for-agent`. À noter : `to-tickets` réorganise volontiers les tâches horizontales de ce plan (d'abord tout le schéma, puis toute l'UI, puis les workflows) en tranches verticales de bout en bout (ex : « séance du jour : proposition → choix → CR » d'un seul tenant). C'est normal et souhaitable, ne pas forcer le découpage horizontal du plan.
4. **Travailler le front** : un ticket à la fois, chacun dans un contexte frais, revue avant de passer au suivant (équivalent subagent-driven). `triage` si des tickets doivent être re-qualifiés.
5. **Glossaire** : amorcer `GLOSSARY.md` avec le vocabulaire du domaine (palier, pompe 0-10, 4x4, cycle resi, carnet de croix, ticklist, Kilter, flash récurrent/rare…) via `domain-modeling`.
6. **Notes pédagogiques** : reporter la « Note pédagogique » de chaque tâche de ce plan dans la description du ticket correspondant (ou dans un `docs/formation.md`), pour conserver le support de formation.

### Correspondance Vibe Studio → code (pour les agents)

| Concept Vibe Studio (design) | Équivalent dans le scaffold `mistral init --preset app` |
|---|---|
| Tables Studio (Profile, Gym, SessionBlock, ExerciseDB, CycleModule, PlanMacro, Seance, Ticklist, Sync) | Tables Postgres, une par entité, mêmes noms et champs ; schéma géré côté `apps/api` (Python) |
| Pages Studio (Séance du jour, CR rapide, Adapter, Plan macro + radar, Carnet de croix) | Pages/composants React + TypeScript dans `apps/web`, mobile-first, mêmes noms d'écran |
| Workflows/agent (propose_session, adapt_session, update_cycle_state, end_of_cycle_review, sync_oblyk) | Workflows Mistral dans `apps/worker` (un workflow par nom) ; la partie "agent" = appel LLM depuis le workflow, ancré sur ExerciseDB |
| Déclencheurs (après CR, fin de cycle) | Triggers/schedules Mistral Workflows, ou appel depuis l'API après écriture du CR |
| Sync Oblyk / export 8a.nu | Endpoints HTTP dans l'API Python (client oblyk-api) + génération CSV |

Les tâches ci-dessous gardent le vocabulaire Studio ; chaque agent applique cette correspondance.

## Global Constraints

- CR de séance remplissable en < 30 s sur mobile (anti-objectif : la saisie ne doit pas devenir une corvée).
- Les règles du protocole de Paul sont la source de vérité : paliers 4x4, calibrage sur les bleus (jamais les rouges), pompe 0-10, chute en série 1-2 = redescente immédiate, progression de palier uniquement si séance sans chute, 48 h de récup min, une seule variable change à la fois.
- Pas de scraping de contenus payants (Lattice, Crimpd, etc.) ; ExerciseDB alimentée manuellement depuis des sources légitimes uniquement.
- 8a.nu : export manuel en v1 (pas d'API officielle).
- V1 personnelle, mobile-first, UI en français.
- Chaque tâche inclut une **note pédagogique** (un concept, ancré aux acquis de Paul, schéma textuel, une question d'architecture) : l'app est aussi un support de formation.

## Review Focus

1. **Friction de saisie** : si le CR demande plus de 30 s, Paul n'en fera plus → test : parcours CR simulé, compter les taps/champs obligatoires (tâche 5).
2. **Dérive des règles** : le workflow doit appliquer les règles du cycle, pas les ignorer → test : scénarios avec chute en série 1, pompe ≥ 8/10 (tâches 3, 4, 6).
3. **Adaptation qui viole "une seule variable à la fois"** → test : une adaptation ne change qu'un bloc ou un paramètre (tâche 4).
4. **Doublons à la synchro Oblyk** : un même envoi ne doit pas créer deux ascensions → test : synchro idempotente, clé d'unicité voie+date (tâche 8).
5. **Re-scoring du radar perdu** : la fin de cycle doit exiger le re-notation des 15 axes avant de proposer le module suivant → test : transition de cycle bloquée sans radar (tâche 7).

---

### Task 1: Modèle de données dans Vibe Studio

**Files (ressources Studio):**
- Create: tables `Profile`, `Gym`, `SessionBlock`, `ExerciseDB`, `CycleModule`, `PlanMacro`, `Seance`, `Ticklist`, `Sync`
- Create: relations entre tables (Seance → CycleModule, Seance → Gym, Ticklist → lieu, etc.)

**Interfaces:**
- Consumes: spec section "Données" (noms et champs listés dans le design doc)
- Produces: schéma complet, chaque table avec ses champs et relations, consommé par toutes les tâches suivantes

- [ ] **Step 1: Créer les 9 tables avec leurs champs** (noms exacts du design doc : Profile avec radar 15 axes 0-5 ; Seance avec palier, chutes, pompe par série, repos réels, blocages, adaptation choisie ; Ticklist avec voie, lieu, date, croix/flash ; etc.)
- [ ] **Step 2: Créer les relations** (Seance appartient à un CycleModule et un Gym ; PlanMacro contient des CycleModule ; ExerciseDB taguée par domaine du radar)
- [ ] **Step 3: Vérifier** : ouvrir chaque table, contrôler champs et relations ; schéma lisible en une passe
- [ ] **Note pédagogique** : concept = **le schéma de données est un contrat**. Ancrage : comme un dict Python dont on fixe les clés et les types de valeurs à l'avance. Schéma textuel : `Seance ──appartient──> CycleModule ──contient──> règles de progression`. Question d'architecture : pourquoi séparer `Seance` (l'événement) de `CycleModule` (la règle) plutôt qu'un seul gros objet ?

### Task 2: Données de départ (seed)

**Files:**
- Modify: tables `Profile`, `Gym`, `CycleModule`, `ExerciseDB`, `PlanMacro`

**Interfaces:**
- Consumes: schéma de la tâche 1
- Produces: profil de Paul rempli, BlocParty enregistré, module "resi" avec les règles du protocole, plan macro initial (cycle resi nov.-déc. 2026), premières entrées ExerciseDB (protocole perso)

- [ ] **Step 1: Remplir Profile** : identité, objectif, N max / N à vue, radar 15 axes (diagnostic coach), + et −, attentes des lundis
- [ ] **Step 2: Créer Gym "BlocParty"** + champ "état du jour" (fréquentation, sections fermées, Kilter dispo)
- [ ] **Step 3: Créer CycleModule "resi"** avec paliers 1 à complet et règles de progression (sans chute, 48 h, une variable à la fois)
- [ ] **Step 4: Créer PlanMacro initial** : bloc "cycle resi nov.-déc. 2026", jalons (lundis coach, sorties Annot)
- [ ] **Step 5: Seed ExerciseDB** : ~10 exercices issus du protocole perso (4x4, cycles pompe/récup, exos échauffement) avec source = "protocole perso"
- [ ] **Step 6: Vérifier** : chaque table a ses données de départ, le radar affiche 15 axes
- [ ] **Note pédagogique** : concept = **l'état initial d'un programme**. Ancrage : comme l'initialisation d'un système embarqué avant la boucle principale. Schéma : `Profile + Gym + CycleModule(resi) + PlanMacro = état de départ de l'app`. Question d'architecture : quelles données doivent être dans le seed (stables) vs saisies à chaque séance (variables) ?

### Task 3: Workflow "proposition de séance"

**Files:**
- Create: workflow `propose_session` (déclenché manuellement ou planifié)

**Interfaces:**
- Consumes: `Seance` (dernière séance, CR), `CycleModule` actif + ses règles, `PlanMacro`, `Gym` (état du jour), `ExerciseDB` (contexte pour l'agent)
- Produces: 2-3 options de séance écrites dans `Seance` (statut "proposée"), consommées par l'UI (tâche 5)

- [ ] **Step 1: Écrire le test de scénario** : étant donné dernière séance = 4x4 palier 2 sans chute, le workflow propose palier 2 confirmé (ou 3 si règle remplie), jamais au-dessus
- [ ] **Step 2: Implémenter le workflow** : lit état du cycle + plan macro + contexte salle → agent rédige 2-3 options d'exercices ancrées sur ExerciseDB → écrit dans `Seance`
- [ ] **Step 3: Vérifier** : lancer le workflow 3 fois avec des états différents (repos fait / pas fait, Kilter dispo / non), contrôler la cohérence avec les règles
- [ ] **Note pédagogique** : concept = **workflow = orchestration de décisions**. Ancrage : comme une `CompletableFuture` Java qui enchaîne des étapes async, ou la file d'événements d'un modèle coopératif embarqué. Schéma : `état cycle + contexte salle ──> workflow ──> 2-3 propositions`. Question d'architecture : pourquoi le workflow lit l'état en base plutôt que de le recevoir en paramètre ?

### Task 4: Workflow "adaptation en direct"

**Files:**
- Create: workflow `adapt_session`

**Interfaces:**
- Consumes: `Seance` proposée du jour, `SessionBlock` (variantes et substitutions), règles du `CycleModule` actif
- Produces: 2-3 adaptations proposées, le choix de Paul enregistré dans `Seance` (champ blocage + adaptation choisie)

- [ ] **Step 1: Écrire les tests de scénarios** : (a) "Kilter indispo" → substitution par un bloc alternatif de même domaine ; (b) "fatigue 7/10" → volume réduit, même structure ; chaque adaptation ne change qu'une variable
- [ ] **Step 2: Implémenter le workflow** : entrée = blocage déclaré (2 taps depuis l'UI) → applique les règles de substitution → propose 2-3 adaptations → enregistre le choix
- [ ] **Step 3: Vérifier** : chaque scénario de blocage (Kilter, foule, section fermée, fatigue, météo Annot) produit des adaptations conformes aux règles
- [ ] **Note pédagogique** : concept = **moteur de règles**. Ancrage : comme une closure Java qui capture son contexte (ici : les règles du cycle) pour décider. Schéma : `blocage ──> règles du cycle ──> substitutions possibles (1 variable max)`. Question d'architecture : où vivent les règles, dans le workflow ou dans la table CycleModule, et pourquoi ?

### Task 5: UI mobile-first

**Files:**
- Create: pages Studio `Séance du jour`, `CR rapide`, `Adapter`, `Plan macro + radar`, `Carnet de croix`

**Interfaces:**
- Consumes: `Seance` (propositions, tâches 3-4), `Profile` (radar), `PlanMacro`, `Ticklist`
- Produces: écrans utilisables à une main à la salle ; le CR tient en un écran

- [ ] **Step 1: Écran "Séance du jour"** : affiche les 2-3 options, bouton "choisir", bouton "adapter" (ouvre l'écran adaptation)
- [ ] **Step 2: Écran "CR rapide"** : champs obligatoires minimaux (palier, chutes, pompe par série, repos réels) + bouton rapide "adaptation faite" ; test : compter les taps (< 30 s)
- [ ] **Step 3: Écran "Adapter"** : déclarer un blocage en 2 taps (liste : Kilter, foule, section fermée, fatigue, météo) → appelle le workflow tâche 4 → affiche les adaptations
- [ ] **Step 4: Écrans "Plan macro + radar" et "Carnet de croix"**
- [ ] **Step 5: Vérifier** : simuler un parcours complet sur mobile : proposition → choix → CR ; compter le temps du CR
- [ ] **Note pédagogique** : concept = **UI = machine à états d'écran**. Ancrage : comme la file unique de l'embarqué, un seul état courant à la fois. Schéma : `Séance du jour ──choisir──> Séance en cours ──CR──> Cycle mis à jour`. Question d'architecture : pourquoi un écran de CR séparé plutôt qu'un formulaire géant sur l'écran de séance ?

### Task 6: Mise à jour de l'état du cycle après CR

**Files:**
- Create: workflow `update_cycle_state` (déclenché après chaque CR)

**Interfaces:**
- Consumes: `Seance` (CR saisi), règles du `CycleModule` actif
- Produces: nouvel état du cycle (palier actuel, dernière séance, récup dûe), consommé par la tâche 3

- [ ] **Step 1: Écrire les tests** : (a) séance sans chute → palier peut monter ; (b) chute en série 1-2 → palier redescend immédiatement ; (c) pompe ≥ 8/10 → flag "repos allongé" ; (d) 48 h de récup min entre séances
- [ ] **Step 2: Implémenter** : applique les règles dans l'ordre, écrit le nouvel état
- [ ] **Step 3: Vérifier** : rejouer les 4 scénarios, contrôler l'état résultant
- [ ] **Note pédagogique** : concept = **machine à états finis**. Ancrage : théorie des langages (automate fini) que Paul connaît. Schéma : `palier 1 ──sans chute──> palier 2 ──sans chute──> palier 3 ──complet──> palier complet ; chute ──> palier -1`. Question d'architecture : pourquoi modéliser le cycle comme un automate plutôt qu'une suite de "si" dans le code ?

### Task 7: Plan macro et transition de cycle

**Files:**
- Create: workflow `end_of_cycle_review`
- Modify: page `Plan macro + radar`

**Interfaces:**
- Consumes: `Seance` du cycle, `Profile` (radar), `PlanMacro`
- Produces: radar re-noté (15 axes), recommandation du module suivant, PlanMacro mis à jour

- [ ] **Step 1: Écrire le test** : fin de cycle sans re-scoring du radar → le workflow bloque la recommandation du module suivant
- [ ] **Step 2: Implémenter** : détecte fin de cycle → exige re-notation radar → agent recommande module suivant (force, technique, mental...) en s'appuyant sur l'évolution du radar → met à jour PlanMacro
- [ ] **Step 3: Vérifier** : simuler une fin de cycle complète
- [ ] **Note pédagogique** : concept = **planification = graphe de dépendances**. Ancrage : composition de `CompletableFuture` (chaque module dépend du précédent + du diagnostic). Schéma : `cycle resi ──> radar re-nôté ──> module suivant ──> PlanMacro v2`. Question d'architecture : le plan macro est-il une liste ordonnée ou un graphe avec branches (ex: si stagnation, changer de module) ?

### Task 8: Intégrations — Oblyk API + export 8a.nu

**Files:**
- Create: workflow `sync_oblyk` (push des ascensions du Ticklist), page/export manuel 8a.nu

**Interfaces:**
- Consumes: `Ticklist`, API Oblyk ([oblyk-api](https://github.com/oblyk/oblyk-api))
- Produces: ascensions poussées sur Oblyk sans doublon (clé voie+date), table `Sync` trace les envois ; export 8a.nu manuel

- [ ] **Step 1: Écrire le test de non-duplication** : même voie+date envoyée deux fois → une seule ascension côté Oblyk
- [ ] **Step 2: Implémenter `sync_oblyk`** : lit Ticklist non synchronisé → push API Oblyk → enregistre dans `Sync`
- [ ] **Step 3: Export 8a.nu manuel** : génération d'un fichier CSV depuis Ticklist (format 8a.nu)
- [ ] **Step 4: Vérifier** : synchro test sur 3 voies, contrôle côté Oblyk, re-synchro sans doublon
- [ ] **Note pédagogique** : concept = **intégration externe = adaptateur**. Ancrage : comme un driver embarqué qui traduit un protocole propriétaire vers ton interface interne. Schéma : `Ticklist ──adaptateur──> API Oblyk ; Ticklist ──export CSV──> 8a.nu`. Question d'architecture : pourquoi un adaptateur dédié plutôt que d'appeler l'API directement depuis l'UI ?

### Task 9: Vérification de bout en bout + récapitulatif formation

- [ ] **Step 1: Parcours complet** : onboarding → proposition → adaptation (Kilter indispo) → CR → état du cycle mis à jour → synchro Oblyk
- [ ] **Step 2: Rejouer les 5 scénarios du Review Focus** et vérifier chacun
- [ ] **Step 3: Récapitulatif formation** (format profil d'apprentissage de Paul : un concept par tâche, ancrage, schéma, question) : schéma de données/contrat, état initial, workflow/orchestration, moteur de règles, UI/machine à états, automate à états finis, graphe de planification, adaptateur d'intégration
