# Process de développement — CroixCap

Niveau de rigueur visé : **équivalent DO-178 DAL C/D** (app perso, pas de risque sécurité des personnes). On garde la traçabilité et les preuves, on allège la revue humaine (spot-checks) et l'indépendance formelle.

## 1. Sources de vérité

- `docs/2026-12-04-app-escalade-design.md` : **doc de design** figé (v1), référence de conception — pas une spec. Toute modification = ADR (change control), jamais d'édition en silence.
- Tickets GitHub (#2–#10) : **un ticket = une fonctionnalité**, pouvant porter **plusieurs exigences** (les critères d'acceptation). C'est plus sain qu'une exigence par ticket.
- `GLOSSARY.md` : vocabulaire obligatoire. `docs/adr/` : décisions actées.

## 2. Traçabilité exigence → test → code

- Chaque test cite le critère de ticket (l'exigence) qu'il vérifie (commentaire ou nommage).
- Chaque PR liste : ticket (fonctionnalité) → critères (exigences) → tests → fichiers touchés.
- Le ticket est fermé par la PR qui le livre ; les résultats de tests sont copiés en commentaire du ticket = dossier de vérification.

## 3. Gate de merge (aucun merge sans les 4)

1. **Tests écrits par un agent *testeur* distinct de l'implémenteur**, joués par l'orchestrateur dès la fin de l'implémentation (résultats en commentaire de PR). Si non-vert : boucle d'itération implémentation ↔ test jusqu'au vert. Non-vert = pas de merge.
2. **Revue outillée en fin de ticket par un agent dédié** : `code-review` + `ponytail-review` sur la diff ; les flags sont traités ou explicitement assumés en commentaire.
3. **Revue humaine** — spot-check défini concrètement (à rendre impossible à contourner : activer « require pull request review before merging » sur `master` et `integration/*`) :
   - **100 %** des PR touchant aux règles du protocole, au schéma/migrations, à la sécurité/auth, à `docs/adr/`, `AGENTS.md`, `PROCESS.md` ;
   - **100 %** des PR de plus de 300 lignes de diff ;
   - sinon **1 PR sur 3 tirée au sort** (les autres sont couvertes par les revues outillées + tests).
4. **Branches protégées** : `master` et `integration/*` exigent une PR (push direct, force-push, suppression interdits).

## 4. Workflow de travail

```
ticket (front) → branche ticket/NN-<slug> depuis integration/croixcap-v1
  → agent implémenteur (subagent, worktree dédié) → push
  → agent testeur (subagent distinct) écrit les tests → orchestrateur les joue
  → si non-vert : itération implémentation ↔ test ; si vert : PR vers integration/croixcap-v1
  → 4 gates → merge squash (message conventionnel)
  → nouveau front → … → revue outillée finale par agent dédié sur integration → PR vers master → revue Paul → merge
```

- Commits : format conventionnel `type(scope): sujet`, imposé par le hook `commit-msg`.
- Jamais de commit direct sur une branche protégée.
- Un seul sujet par PR (un ticket = une PR).

## 5. Modèles par rôle (A/B ticket #4 du 2026-12-05, réaligné le 2027-01-02 sur la famille Mistral 5)

| Rôle | Modèle | Pourquoi |
|---|---|---|
| Orchestrateur (session principale) | `mistral-large-4-0` | 1M ctx, jugement, natif Vibe |
| Implémenteur | `mistral-5-0-flash` | positionnement catalogue « frontier reasoning for agentic and coding workloads », raisonnement jusqu'à max, 1M ctx |
| Testeur | `mistral-5-0-nano` | « high-volume, cost- and latency-sensitive workloads » : tests bien définis, volume |
| Relecteur (code-review / ponytail-review) | `mistral-5-0-flash` | raisonnement long sur toute la diff en contexte |
| Explorateur / recherche / brouillons | `mistral-5-0-nano` | reprend le rôle « coût réduit » de GLM-5.3-Flash dans la famille Mistral (provider unique) |

Historique : A/B du 2026-12-05 sur le ticket #4 — ML4 battait GLM-5.3 (réutilisation des constantes, test du seuil pompe ≥ 8/10, +1 test métier), GLM-5.3 restant l'alternative moins chère (~9×) pour l'explorateur. Réalignement du 2027-01-02 : la famille Mistral 5 (flash/nano) est sortie depuis ; les IDs `mistral-5-0-flash` / `mistral-5-0-nano` sont acceptés tels quels dans les `active_model` des profils (vérifié par sondes). Disponibilité interactive de `mistral-5-0-flash` à confirmer au prochain démarrage de session (constat « not available » le 2027-01-02 avec repli sur ML4) — si un profil est rejeté, revert d'une ligne vers `mistral-large-4-0`.

Implémentation : profils subagents dans `.vibe/agents/*.toml` (`active_model` épinglé par rôle), spawnés par `config_name`.

## 6. Preuves et enregistrements

- Résultats de tests, revues outillées et revue humaine : commentaires PR + ticket.
- Décisions d'architecture/process : ADR dans `docs/adr/`.
- Recherche : rapports Markdown dans `docs/` (ex. état de l'art UX).
- Choix de modèles : cette section + résultat du A/B.
