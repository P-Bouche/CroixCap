# CroixCap

Application personnelle de suivi et de planification d'entraînement en escalade. Elle propose la séance du jour sous forme de 2 à 3 options à choisir, enregistre le compte rendu de séance en moins de 30 secondes (mobile-first) et tient le carnet de croix synchronisé avec Oblyk. L'interface et les données sont en français.

## Sommaire

- [Prérequis](#prérequis)
- [Installation](#installation)
- [Lancer l'application en local](#lancer-lapplication-en-local)
- [Vérifier que tout fonctionne](#vérifier-que-tout-fonctionne)
- [Lancer les tests](#lancer-les-tests)
- [Architecture](#architecture)
- [Vocabulaire métier](#vocabulaire-métier)
- [Documentation](#documentation)

## Prérequis

| Outil | Rôle | Installation |
|---|---|---|
| Docker Desktop | Base de données Postgres en conteneur | [docker.com](https://www.docker.com/products/docker-desktop/) — activer le moteur WSL 2 |
| CLI Mistral (`mistral`) | Lance le développement local et le déploiement | voir [documentation Mistral](https://docs.mistral.ai) |
| Bun 1.4.4 et `uv` | Dépendances web et Python | installés par `tools/install.sh` |

## Installation

```bash
# 1. Cloner le dépôt
 git clone https://github.com/P-Bouche/CroixCap.git
 cd CroixCap

# 2. Installer les dépendances (bun, uv, paquets)
 bash tools/install.sh

# 3. Configurer les variables d'environnement
 cp .env.example .env   # puis renseigner MISTRAL_API_KEY dans .env
```

## Lancer l'application en local

```bash
# 1. Démarrer Docker Desktop, puis la base Postgres
 docker run -d --name croixcap-postgres -p 5432:5432 \
   -e POSTGRES_PASSWORD=postgres \
   -v croixcap-pgdata:/var/lib/postgresql/data \
   postgres:16

# 2. Appliquer les migrations de la base (une seule fois, ou après un changement de schéma)
 nx run db:migrate

# 3. Lancer l'application
 mistral dev
```

> **Note** : en développement, les migrations sont de toute façon appliquées automatiquement au démarrage. `nx run db:migrate` reste obligatoire avant un déploiement en production.

L'application est alors disponible sur l'URL affichée par `mistral dev` (par défaut `http://<app>.apps.localhost:8080`, ex. `http://croixcap.apps.localhost:8080` — ne pas utiliser le port du serveur Vite directement, il contourne la gateway d'authentification).

**Notes importantes** :

- La gateway Mistral lit `MISTRAL_API_KEY` dans l'environnement du **shell**, pas dans le `.env` du repo (réservé aux apps). Faire `mistral login` une fois, ou `export MISTRAL_API_KEY=...` avant `mistral dev`, sinon les appels proxyés vers l'API Mistral échouent avec « Could not work out which organisation ».
- En dev local, le seed n'est pas appliqué automatiquement (seulement via `python -m cli pre-start` sur Mistral Apps) : sur une base neuve, l'appliquer une fois.
- `mistral dev` exige **Docker** (base Postgres) : si `docker info` échoue, le lancement plante — démarrer Docker d'abord. Le panneau Ports de VS Code peut afficher des entrées « Auto Forwarded » fantômes (ports internes de VS Code), sans lien avec l'app.

**Gotchas agents** (rétro 2026-12-08) :

- `gh pr edit` est cassé (bug GraphQL « Projects classic deprecated ») : modifier un body de PR via `jq -n --rawfile b body.md '{body: $b}' | gh api -X PATCH repos/P-Bouche/CroixCap/pulls/<n> --input -`.
- Ne jamais mettre de backticks dans une chaîne passée à `gh --body "..."` (substitution de commande par le shell) : toujours `--body-file` avec heredoc quoté (`<<'EOF'`).
- Le hook `commit-msg` refuse `#` dans le scope et un sujet > 72 caractères.
- Ne jamais squash-merger une PR de branche de travail tant que d'autres PR s'appuient dessus (leurs branches restent en conflit) : merge commit obligatoire, squash réservé à integration→master.
- Protection de branche à activer côté GitHub : « require pull request review before merging » sur `master` et `integration/*` (gate revue humaine PROCESS.md §3.3).

## Vérifier que tout fonctionne

```bash
curl http://localhost:3000/api/health        # {"status": "ok", ...}
curl http://localhost:3000/api/health/ready  # {"status": "ready", ...}
curl http://localhost:3000/api/v1/ticklist    # [] — liste vide au premier lancement
```

## Lancer les tests

Une commande par brique :

```bash
# Base de données et workflows (packages/py/db)
bash tools/uv.sh run --directory packages/py/db --with pytest pytest tests/ -q

# API FastAPI (apps/api)
bash tools/uv.sh run --directory apps/api --with pytest pytest tests/ -q

# Web (apps/web)
cd apps/web && bun test --preload ./src/test/setup.js
```

**Limites connues** : les suites `test_*_pg.py` se skippent automatiquement sans Postgres accessible (elles exigent `RUN_PG_CONTRACT=1` et une `DATABASE_URL` valide, via `bunx nx run db:test-pg-contract`) ; sans Postgres, quelques tests moteur/observabilité (`test_db_engine.py`, `test_metrics.py`) passent en erreur pour la même raison.

## Architecture

Architecture hybride (décision actée, voir `docs/adr/0001-architecture-hybride-donnees-workflows.md`) :

- **Données** : base Postgres structurée (`Profile`, `Gym`, `SessionBlock`, `ExerciseDB`, `CycleModule`, `PlanMacro`, `Seance`, `Ticklist`, `Sync` dans `packages/py/db/src/db/models/`) ;
- **Décision** : workflows (`packages/py/db/src/db/workflows/`) qui encodent les règles du protocole d'entraînement telles quelles ;
- **API** : FastAPI (`apps/api`) ;
- **Web** : React / TanStack Start, mobile-first (`apps/web`).

## Vocabulaire métier

Le vocabulaire du domaine (palier, pompe, 4x4, blocage, carnet de croix…) est défini dans `GLOSSARY.md` — s'y référer plutôt qu'inventer des synonymes.

## Documentation

- `docs/2026-12-04-app-escalade-design.md` — design approuvé (source de vérité) ;
- `docs/2026-12-04-app-escalade-plan.md` — plan de construction et stack ;
- `docs/2026-12-05-ux-etat-de-l-art.md` — état de l'art UX/UI ;
- `docs/guide-deploiement-test-utilisateur.md` — déploiement et test utilisateur pas à pas ;
- `docs/adr/` — décisions d'architecture actées ;
- `docs/PROCESS.md` — processus de développement ;
- `docs/agents/` — conventions pour les agents (issue tracker, triage, domaine).
