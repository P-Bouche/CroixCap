# ADR 002 — Autonomie micro/macro : l'app pilote la séance, l'utilisateur valide le plan

## Décision

**L'app ajuste seule tout ce qui est réversible et contenu dans la séance en cours** (allonger un repos, réduire une série, arrêter plus tôt sur signal de fatigue). **Toute écriture dans le protocole** (palier, charge, dominante, calendrier, grille) **est une carte « proposition » exigeant une validation explicite, en un geste, jamais appliquée tacitement.** L'app pilote le micro (la séance), l'utilisateur valide le macro (le plan).

## Fondement

Cette décision fonde le paragraphe **« Autonomie de l'app — résolu »** de la section « Décisions de fonctionnement » du contrat de vision (`docs/PRODUCT.md`, grill du 10 décembre 2026) : « l'app ajuste seule tout ce qui est réversible et contenu dans la séance en cours (allonger un repos, réduire une série, arrêter plus tôt sur signal de fatigue) ; toute écriture dans le protocole (palier, charge, dominante, calendrier, grille) est une carte “proposition” exigeant une validation explicite, en un geste, jamais appliquée tacitement. L'app pilote le micro (la séance), l'utilisateur valide le macro (le plan). »

## Conséquences

- Aucun workflow ou agent ne peut écrire dans le protocole sans passer par une carte « proposition » soumise à validation explicite de l'utilisateur.
- Les ajustements intra-séance (repos, volume, arrêt anticipé) sont appliqués directement, et restent réversibles (contrat de l'écran principal : « effet visible et réversible »).
