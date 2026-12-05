# Process de développement — CroixCap

Niveau de rigueur visé : **équivalent DO-178 DAL C/D** (app perso, pas de risque sécurité des personnes). On garde la traçabilité et les preuves, on allège la revue humaine (spot-checks) et l'indépendance formelle.

## 1. Sources de vérité

- `docs/2026-12-04-app-escalade-design.md` : spec figée (v1). Toute modification = ADR (change control), jamais d'édition en silence.
- Tickets GitHub (#2–#10) : chaque ticket = une exigence, avec critères d'acceptation.
- `GLOSSARY.md` : vocabulaire obligatoire. `docs/adr/` : décisions actées.

## 2. Traçabilité exigence → test → code

- Chaque test cite le critère de ticket qu'il vérifie (commentaire ou nommage).
- Chaque PR liste : exigence (ticket) → tests → fichiers touchés.
- Le ticket est fermé par la PR qui le livre ; les résultats de tests sont copiés en commentaire du ticket = dossier de vérification.

## 3. Gate de merge (aucun merge sans les 4)

1. **Tests exécutés par l'orchestrateur** (pas seulement rapportés par l'implémenteur), résultats en commentaire de PR. Non-vert = pas de merge.
2. **Revue outillée systématique** : `code-review` + `ponytail-review` sur la diff ; les flags sont traités ou explicitement assumés en commentaire.
3. **Revue humaine** : Paul revoit systématiquement les PR qui touchent aux règles du protocole, au schéma de données, ou à la sécurité ; les autres PR (docs, UI isolée) en spot-check.
4. **Branches protégées** : `master` et `integration/*` exigent une PR (push direct, force-push, suppression interdits).

## 4. Workflow de travail

```
ticket (front) → branche ticket/NN-<slug> depuis integration/croixcap-v1
  → implémenteur (subagent, worktree dédié, skill tdd) → push
  → PR vers integration/croixcap-v1 → 4 gates → merge squash (message conventionnel)
  → nouveau front → … → code-review final sur integration → PR vers master → revue Paul → merge
```

- Commits : format conventionnel `type(scope): sujet`, imposé par le hook `commit-msg`.
- Jamais de commit direct sur une branche protégée.
- Un seul sujet par PR (un ticket = une PR).

## 5. Preuves et enregistrements

- Résultats de tests, revues outillées et revue humaine : commentaires PR + ticket.
- Décisions d'architecture/process : ADR dans `docs/adr/`.
- Recherche : rapports Markdown dans `docs/` (ex. état de l'art UX).
