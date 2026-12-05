# Guide de déploiement + test utilisateur — CroixCap

Ce guide décrit uniquement des procédures vérifiables dans ce repo : déploiement via la CLI
Mistral (`mistral deploy`), développement local (`mistral dev`), et test utilisateur manuel du
parcours complet de l'app. Sources de vérité : `mistral.json`, `deploy/docker/`,
`docs/2026-12-04-app-escalade-plan.md`, `docs/2026-12-04-app-escalade-design.md`,
`packages/py/db/src/db/seed.py`.

## 1. Prérequis déploiement

- CLI Mistral installée et **login navigateur** effectué : `mistral login` (ouvre le navigateur
  pour s'authentifier auprès de Vibe Studio).
- **Dockerfiles committés** dans le repo : `deploy/docker/Dockerfile.api` (cible `api`) et
  `deploy/docker/Dockerfile.web` (cible `runtime`), référencés par `mistral.json`.
- **`mistral.json`** décrit les trois modules à déployer :
  - `api` (Python/FastAPI, port 3000, route `/api`, build `Dockerfile.api`) ;
  - `web` (TanStack Start, port 3001, route `/`, build `Dockerfile.web`, servi en statique) ;
  - `postgres` (module managé Studio, engine Postgres).
- **Secrets à renseigner dans Vibe Studio** avant le déploiement :
  - `MISTRAL_API_KEY` (obligatoire — sans elle l'API tourne en mode dégradé ;
    vérifiable via `GET /api/health`, champ `deps.mistral.configured`) ;
  - les credentials du compte **Oblyk** pour la synchro du carnet de croix.
- Pour le développement local (`mistral dev`) : Docker lancé (la DB tourne en conteneur via
  `deploy/docker/postgres/init/00-extensions.sql`) et `MISTRAL_API_KEY` renseigné dans le
  `.env` du scaffold.

## 2. Procédure `mistral deploy` étape par étape

1. Se placer à la racine du repo, sur la branche à déployer (jamais `master` sans revue).
2. `mistral login` si ce n'est pas déjà fait (login navigateur).
3. Vérifier que `mistral.json` est à jour (modules `api`, `web`, `postgres`) et que les
   Dockerfiles sont committés.
4. Renseigner les secrets dans Vibe Studio (section secrets de l'app `croixcap`).
5. Lancer le déploiement : `mistral deploy`.
6. Suivre le build dans le terminal ; à la fin, la CLI affiche les URLs des modules déployés.

### Vérification post-déploiement

- Ouvrir l'URL du module `web` (route `/`) : la page d'accueil CroixCap (écran « Séance du jour »)
  doit s'afficher.
- Ouvrir l'URL du module `api` (route `/api`) :
  - `GET /api/health` → `{"status": "ok", ...}` avec `deps.mistral.configured: true` et la
    dépendance postgres `reachable: true` ;
  - `GET /api/health/ready` → `{"status": "ready", ...}` ;
  - `GET /api/docs` → la documentation Swagger de l'API (FastAPI).
- Smoke test des endpoints métier (voir §3 pour les appels exacts) : `POST /api/v1/seance/du-jour`
  doit renvoyer 2-3 options de séance grâce au seed.

## 3. Procédure de test utilisateur (Paul, compte réel)

### 3.1 Données de départ : le seed couvre le scénario

Le seed (`packages/py/db/src/db/seed.py`, idempotent, exécuté au démarrage via
`python -m cli pre-start`) fournit :

- **Profil Paul Bouche** : objectif principal (cycle 4x4 + 7a+), N max 7a, N à vue 6c+,
  **radar 15 axes 0-5 sur 4 domaines** (Physique, Technique, Tactique, Mental), +/−,
  attentes des lundis ;
- **Salle BlocParty** avec état du jour (fréquentation calme, Kilter disponible) ;
- **Module de cycle `resi`** (règles 4x4 : paliers, calibrage bleus, pompe 0-10, 48 h de récup,
  une seule variable à la fois), palier actuel 1 ;
- **Plan macro** « Cycle resi nov.–déc. 2026 » (jalons lundi coach + sortie Annot, objectifs) ;
- **ExerciseDB** : 11 exercices du protocole perso.

Les séances, le carnet de croix et la synchro restent vides : ils se remplissent au fil du test.

### 3.2 Onboarding (profil / radar)

1. Ouvrir l'app déployée (route `/`), écran d'accueil.
2. Vérifier l'écran **plan macro + radar** : le profil Paul, le plan macro et le radar seedés
   sont visibles. (Le radar est rempli à l'onboarding et re-noté à chaque fin de cycle pour
   choisir le module suivant — design §Diagnostic initial.)

### 3.3 Scénario manuel de bout en bout

1. **Proposition** — écran « Séance du jour » (ou `POST /api/v1/seance/du-jour` avec le nom de
   la salle et son état du jour) : l'app propose **2-3 options** de séance dans le contexte de
   la salle (palier proposé, récupération restante, repos allongé si pompe ≥ 8).
2. **Choix** — choisir une option (`POST /api/v1/seance/choisir`) : la séance du jour est
   enregistrée.
3. **Adaptation** — si un blocage survient à la salle (Kilter indisponible, salle pleine,
   fatigue), déclarer le blocage sur l'écran d'adaptation (2 taps) : une seule variable
   change à la fois.
4. **Compte rendu (CR)** — en fin de séance, remplir l'écran **CR rapide** (< 30 s sur mobile) :
   palier, chutes, pompe 0-10 par série, repos réels, blocages, durée.
5. **Carnet de croix** — saisir une croix ou un flash via le chat de l'écran carnet de croix
   (`POST /api/v1/ticklist` : voie, lieu, date, réalisation `croix`/`flash`, note), puis
   vérifier la liste (`GET /api/v1/ticklist`, voies les plus récentes d'abord).
6. **Synchro Oblyk** — le carnet de croix se pousse vers Oblyk via l'API (design §Intégrations) ;
   8a.nu reste un export manuel en v1.

### 3.4 Remonter un bug

Ouvrir une issue GitHub sur `P-Bouche/CroixCap` avec le label **`needs-triage`** :

```bash
gh issue create --repo P-Bouche/CroixCap --title "Bug : <résumé>" --label needs-triage \
  --body "Étape du guide concernée, comportement attendu, comportement observé, capture si besoin."
```

Le label `needs-triage` signifie que le mainteneur doit évaluer le ticket
(voir `docs/agents/triage-labels.md`).
