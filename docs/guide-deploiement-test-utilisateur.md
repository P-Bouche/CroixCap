# Guide de déploiement et de test utilisateur — CroixCap

Ce guide décrit des procédures vérifiables dans ce dépôt : le lancement en local (sans expérience de développement requise), le déploiement via la CLI Mistral (`mistral deploy`) et le test utilisateur manuel du parcours complet de l'application.

**Sources de vérité** : `mistral.json`, `deploy/docker/`, `docs/2026-12-04-app-escalade-plan.md`, `docs/2026-12-04-app-escalade-design.md`, `packages/py/db/src/db/seed.py`.

## Sommaire

1. [Lancer l'application en local](#1-lancer-lapplication-en-local)
2. [Déployer en production](#2-déployer-en-production)
3. [Vérifications après déploiement](#3-vérifications-après-déploiement)
4. [Test utilisateur pas à pas](#4-test-utilisateur-pas-à-pas)
5. [Remonter un bug](#5-remonter-un-bug)

---

## 1. Lancer l'application en local

### 1.1 Prérequis

| Outil | Pourquoi | Installation |
|---|---|---|
| Docker Desktop | La base Postgres tourne dans un conteneur | [docker.com](https://www.docker.com/products/docker-desktop/) — sous Windows/WSL, activer le moteur « WSL 2 based engine » |
| CLI Mistral (`mistral`) | Lance l'application en local et la déploie | `pip install mistral` (voir documentation Mistral) |
| Git | Cloner le dépôt | [git-scm.com](https://git-scm.com/) |

### 1.2 Installation

```bash
git clone https://github.com/P-Bouche/CroixCap.git
cd CroixCap
bash tools/install.sh        # installe bun, uv et les dépendances
cp .env.example .env         # puis renseigner MISTRAL_API_KEY dans .env
```

### 1.3 Démarrage

```bash
# 1. Docker Desktop doit être lancé, puis démarrer la base Postgres :
docker run -d --name croixcap-postgres -p 5432:5432 \
  -e POSTGRES_PASSWORD=postgres \
  -v croixcap-pgdata:/var/lib/postgresql/data \
  postgres:16

# 2. Appliquer les migrations de la base :
nx run db:migrate

# 3. Lancer l'application :
mistral dev
```

L'URL de l'application est affichée dans le terminal (par défaut `http://localhost:8080`).

> En développement, les migrations sont de toute façon appliquées automatiquement au démarrage de l'API. L'étape `nx run db:migrate` reste **obligatoire avant tout déploiement** (voir §2).

### 1.4 Vérification rapide

```bash
curl http://localhost:3000/api/health        # attendu : {"status": "ok", ...}
curl http://localhost:3000/api/health/ready  # attendu : {"status": "ready", ...}
curl http://localhost:3000/api/v1/ticklist    # attendu : [] (liste vide au premier lancement)
```

### 1.5 Problèmes fréquents

| Symptôme | Cause | Solution |
|---|---|---|
| `ConnectionRefusedError 127.0.0.1:5432` au démarrage | Postgres n'est pas démarré | Lancer le conteneur Docker de l'étape 1.3 |
| `503` sur `/api/health/ready` en production | Schéma de base non à jour | Exécuter `nx run db:migrate` avant de servir le trafic |
| `500` sur un endpoint métier au premier lancement | Migrations non appliquées | Exécuter `nx run db:migrate`, puis relancer |

---

## 2. Déployer en production

### 2.1 Prérequis

- CLI Mistral installée et authentifiée : `mistral login` (ouvre le navigateur pour s'authentifier auprès de Vibe Studio) ;
- le dépôt contient les Dockerfiles : `deploy/docker/Dockerfile.api` (module `api`) et `deploy/docker/Dockerfile.web` (module `web`), référencés par `mistral.json` ;
- `mistral.json` décrit les trois modules déployés :
  - `api` — Python/FastAPI, port 3000, route `/api` ;
  - `web` — TanStack Start, port 3001, route `/`, servi en statique ;
  - `postgres` — module managé Vibe Studio (moteur Postgres) ;
- secrets renseignés dans Vibe Studio (section secrets de l'app `croixcap`) :
  - `MISTRAL_API_KEY` (obligatoire — sans elle l'API tourne en mode dégradé ; vérifiable via `GET /api/health`, champ `deps.mistral.configured`) ;
  - credentials du compte **Oblyk** pour la synchronisation du carnet de croix.

### 2.2 Procédure

```bash
# 1. Se placer à la racine du dépôt, sur la branche à déployer
git checkout <branche>

# 2. Appliquer les migrations sur la base de production — AVANT le déploiement
nx run db:migrate

# 3. Lancer le déploiement
mistral deploy
```

Suivre le build dans le terminal ; à la fin, la CLI affiche les URLs des modules déployés.

> **Important** : l'API de production n'applique jamais les migrations automatiquement. Si le schéma n'est pas à jour, la sonde `/api/health/ready` renvoie `503` et le démarrage signale `nx run db:migrate`. Toujours exécuter l'étape 2 avant `mistral deploy`.

---

## 3. Vérifications après déploiement

| Vérification | Commande / URL | Résultat attendu |
|---|---|---|
| Page d'accueil | URL du module `web` (route `/`) | L'écran d'accueil CroixCap (« Séance du jour ») s'affiche |
| Santé de l'API | `GET /api/health` | `{"status": "ok"}` avec `deps.mistral.configured: true` et postgres `reachable: true` |
| Disponibilité | `GET /api/health/ready` | `{"status": "ready"}` |
| Documentation API | `GET /api/docs` | La documentation Swagger (FastAPI) s'affiche |
| Smoke test métier | `POST /api/v1/seance/du-jour` | 2 à 3 options de séance (grâce au seed) |

---

## 4. Test utilisateur pas à pas

### 4.1 Données de départ

Le seed (`packages/py/db/src/db/seed.py`, idempotent, exécuté au démarrage via `python -m cli pre-start`) fournit :

- **Profil Paul Bouche** : objectif principal (cycle 4x4 + 7a+), N max 7a, N à vue 6c+, radar 15 axes sur 4 domaines (Physique, Technique, Tactique, Mental) ;
- **Salle BlocParty** avec son état du jour (fréquentation calme, Kilter disponible) ;
- **Module de cycle `resi`** (règles 4x4 : paliers, calibrage sur les bleus, pompe 0-10, 48 h de récup, une seule variable modifiée à la fois), palier actuel 1 ;
- **Plan macro** « Cycle resi nov.–déc. 2026 » (jalons lundi coach et sortie Annot) ;
- **ExerciseDB** : 11 exercices du protocole personnel.

Les séances, le carnet de croix et la synchro restent vides : ils se remplissent au fil du test.

### 4.2 Parcours à tester

| # | Étape | Action | Résultat attendu |
|---|---|---|---|
| 1 | Accueil | Ouvrir l'app (route `/`) | Écran « Séance du jour » avec le plan macro et le radar seedés |
| 2 | Proposition | Écran « Séance du jour » (ou `POST /api/v1/seance/du-jour`) | 2 à 3 options de séance adaptées au contexte de la salle |
| 3 | Choix | Choisir une option (`POST /api/v1/seance/choisir`) | La séance du jour est enregistrée |
| 4 | Adaptation | Déclarer un blocage (Kilter indisponible, salle pleine, fatigue) | Une substitution conforme au cycle est proposée ; une seule variable change |
| 5 | Compte rendu | Remplir l'écran CR rapide en fin de séance | CR enregistré en moins de 30 s (palier, chutes, pompe par série, repos, blocages) |
| 6 | Carnet de croix | Saisir une croix ou un flash (`POST /api/v1/ticklist`) puis consulter `GET /api/v1/ticklist` | La voie apparaît en tête de liste |
| 7 | Synchro Oblyk | Vérifier la synchro du carnet de croix | Le carnet est poussé vers Oblyk ; l'export 8a.nu reste manuel en v1 |

---

## 5. Remonter un bug

Ouvrir une issue GitHub sur `P-Bouche/CroixCap` avec le label `needs-triage` :

```bash
gh issue create --repo P-Bouche/CroixCap --title "Bug : <résumé>" --label needs-triage \
  --body "Étape du guide concernée, comportement attendu, comportement observé, capture si besoin."
```

Le label `needs-triage` signifie que le mainteneur doit évaluer le ticket (voir `docs/agents/triage-labels.md`).
