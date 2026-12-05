# CroixCap

App perso de suivi et planification d'entraînement escalade : elle suit les séances via un compte rendu rapide (< 30 s, mobile-first), propose la séance du jour sous forme de 2-3 options choisies, et tient le carnet de croix synchronisé avec Oblyk. L'interface et les données sont en français.

## Architecture

Architecture hybride (décision actée) : base Postgres structurée pour les données (`Profile`, `Gym`, `SessionBlock`, `ExerciseDB`, `CycleModule`, `PlanMacro`, `Seance`, `Ticklist`, `Sync` dans `packages/py/db/src/db/models/`) + workflows de décision (`packages/py/db/src/db/workflows/`) qui encodent les règles du protocole telles quelles + API FastAPI (`apps/api`) + web mobile-first React/TanStack Start (`apps/web`). Voir `docs/adr/0001-architecture-hybride-donnees-workflows.md`.

## Vocabulaire

Le vocabulaire métier (palier, pompe, 4x4, blocage, carnet de croix…) est défini dans `GLOSSARY.md` — s'y référer plutôt qu'inventer des synonymes.

## Lancer en local

Prérequis :

- Docker lancé (la base Postgres tourne en conteneur) ;
- `MISTRAL_API_KEY` renseigné dans le `.env` à la racine (voir `.env.example`) ;
- les dépendances installées : `bash tools/install.sh` (bun 1.4.4 et uv requis).

Puis :

```bash
mistral dev
```

## Lancer les tests

Trois commandes, une par brique :

```bash
# Base de données et workflows (packages/py/db)
bash tools/uv.sh run --no-sync --with pytest --with pytest-asyncio pytest packages/py/db/tests -q -o asyncio_mode=auto

# API FastAPI (apps/api)
bash tools/uv.sh run --no-sync --with pytest --with pytest-asyncio pytest apps/api/tests -q -o asyncio_mode=auto

# Web (apps/web)
bunx nx run web:test
```

Limites connues : les suites `test_*_pg.py` se skippent toutes seules sans Postgres live (elles exigent `RUN_PG_CONTRACT=1` et une `DATABASE_URL` atteignable, via `bunx nx run db:test-pg-contract`) ; sans Postgres live, quelques tests moteur/otel (`test_db_engine.py`, `test_metrics.py`) passent en erreur pour la même raison.

## Documentation

- `docs/2026-12-04-app-escalade-design.md` — design approuvé (source de vérité) ;
- `docs/2026-12-04-app-escalade-plan.md` — plan de construction et stack ;
- `docs/2026-12-05-ux-etat-de-l-art.md` — état de l'art UX/UI ;
- `docs/adr/` — décisions d'architecture actées ;
- `docs/agents/` — conventions pour les agents (issue tracker, triage, domaine).
