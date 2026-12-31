# CroixCap — app perso d'entraînement escalade

## Contexte

- **Contrat de vision : `docs/PRODUCT.md` (réalignement produit, décisions du 10 décembre 2026 figées). Toute vague de code cite le contrat de vision (`docs/PRODUCT.md`) et démontre qu'elle ne le viole pas.**
- Avant de toucher aux règles d'entraînement, au modèle de données ou aux workflows : lire `docs/2026-12-04-app-escalade-design.md` (design approuvé, source de vérité).
- Pour la correspondance Vibe Studio → scaffold (stack, noms de modules, notes pédagogiques) : lire `docs/2026-12-04-app-escalade-plan.md`.
- Utiliser le vocabulaire de `GLOSSARY.md` (palier, pompe, 4x4, resi, CR, blocage, carnet de croix).

## Workflow git

- Ne jamais commiter directement sur `master` : créer une branche `feat/<sujet>` (ou `fix/`, `docs/`), ouvrir une PR avec `gh pr create`, merger après revue. `master` reste déployable à tout moment.
- Commits au format conventionnel `type(scope): sujet` (feat, fix, docs, chore, refactor, test, style, build, ci, perf), sujet ≤ 72 caractères — imposé par le hook `commit-msg`.

## Garde-fous

- Les règles du protocole d'entraînement s'appliquent telles quelles : le code les encode, il ne les réinterprète ni ne les optimise.
- Le compte rendu de séance tient en moins de 30 secondes sur mobile : toute proposition d'écran ou de flux qui allonge la saisie est refusée.
- Les contenus d'exercices proviennent de sources légitimes uniquement (protocole perso, coach, contenus publics).
- L'interface et les données métier sont en français.

## Format de réponse attendu

Pour toute tâche non triviale (ticket, bug, revue), structurer la réponse :
1. Objectif — ce qui est livré, en une phrase.
2. Analyse — fichiers touchés et pourquoi.
3. Risques — ce qui a été vérifié, ce qui ne l'a pas été.
4. Tests — commandes jouées et résultats copiés tels quels.
5. Limites — hypothèses et raccourcis (`shortcut: ...`) assumés.
Ne jamais inventer de données manquantes : poser l'hypothèse et son niveau de confiance.

## Agent skills

### Issue tracker

Issues live as GitHub issues in `P-Bouche/CroixCap` (via the `gh` CLI). See `docs/agents/issue-tracker.md`.

### Triage labels

The five canonical triage labels are used as-is: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context layout: one `GLOSSARY.md` + `docs/adr/` at the repo root. See `docs/agents/domain.md`.
