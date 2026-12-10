# CroixCap

Vocabulaire du domaine de l'application de suivi et planification d'entraînement escalade de Paul. L'UI et les données sont en français ; les noms d'entités conservent les noms anglais du design (`Seance`, `PlanMacro`, …) pour rester alignés avec le schéma de la base.

## Séance et compte rendu

**Séance** (`Seance`):
Session d'entraînement prévue ou réalisée, porteuse de son compte rendu. Une séance est soit *proposée*, soit *réalisée*.
_Avoid_: session (ambigu avec session utilisateur), workout

**Compte rendu (CR)**:
Bilan rapide d'une séance réalisée, saisissable en moins de 30 s : palier, chutes, pompe par série, repos réels, blocages, adaptation choisie.
_Avoid_: rapport, feedback, bilan

**Pompe**:
Intensité ressentie d'une série, notée de 0 à 10. Seuil d'alerte à 8/10 (repos allongé).
_Avoid_: fatigue, difficulté, effort

**Chute**:
Abandon d'une voie en cours de série. En série 1-2, elle entraîne une redescente immédiate du palier.
_Avoid_: échec, tentative

## Cycle et plan

**Cycle** (`CycleModule`):
Module d'entraînement (resi, force, technique, mental…) avec ses propres règles de progression et de CR.
_Avoid_: programme, bloc d'entraînement

**Palier**:
Niveau courant du cycle 4x4, de 1 à *complet*. Ne progresse que si la séance est sans chute ; redescend immédiatement en cas de chute en série 1-2.
_Avoid_: niveau, grade

**Plan macro** (`PlanMacro`):
Enchaînement de cycles sur plusieurs semaines, avec jalons (lundis coach, sorties falaise) et objectifs.
_Avoid_: planning, calendrier

**Jalon**:
Échéance fixe du plan macro : rendez-vous coach, sortie en falaise.
_Avoid_: milestone, objectif, deadline

**Blocage**:
Empêchement déclaré en direct à la salle (Kilter indisponible, salle pleine, section fermée, fatigue, météo).
_Avoid_: problème, contrainte

**Adaptation**:
Substitution proposée suite à un blocage, conforme aux règles du cycle et ne changeant qu'une seule variable à la fois. Le choix est enregistré dans la séance.
_Avoid_: modification, changement, ajustement

## Protocole de Paul

**4x4**:
Protocole de résistance : 4 séries de 4 voies, calibrées sur les bleus (jamais les rouges).
_Avoid_: fractionné, intervalles

**Calibrage**:
Choix de la couleur de référence des paliers — toujours les bleus, jamais les rouges.
_Avoid_: étalonnage, niveau de référence

**Récup**:
Repos obligatoire entre deux séances, minimum 48 h.
_Avoid_: repos, pause

**N max**:
Niveau le plus dur réalisé à ce jour (actuellement 7a).
_Avoid_: PR, record, max

**N à vue**:
Niveau le plus dur réalisé en flash.
_Avoid_: niveau flash, max à vue

## Périodisation et effort (contrat de vision — `docs/PRODUCT.md`)

Définitions reprises du document produit, décisions figées du 10 décembre 2026.

**Bloc (de périodisation)**:
6 semaines avec une dominante prioritaire (ex. resi, puis force) ; les autres systèmes physiques sont maintenus en entretien à dose réduite (1 séance/semaine ou intégrée à l'échauffement). La fin d'un bloc est la date (6 semaines), jamais le ressenti.
_Distinction_: ne pas confondre avec **Bloc** (`SessionBlock`) défini plus bas, unité interchangeable d'une séance.
_Avoid_: cycle d'entraînement, phase

**Macrocycle**:
2 blocs de 6 semaines (12 semaines), borné par l'objectif daté, avec le rituel de test à chaque fin de bloc.
_Avoid_: saison, programme annuel

**Dominante**:
Système physique prioritaire d'un bloc (parmi force, puissance, endurance de force, capacité aérobie). Proposée par l'app (objectif daté, tests, historique), validée par l'utilisateur.
_Avoid_: focus, spécialité

**Entretien**:
Maintien des systèmes physiques non dominants pendant un bloc, à dose réduite (1 séance/semaine ou intégrée à l'échauffement).
_Avoid_: maintenance, récupération active

**Régime**:
Pour une séance libre, le type de sortie, axe indépendant du lieu (salle ou falaise) : volume tranquille, à vue/flash, travail de projet, chaînage. Le couple lieu × régime détermine l'impact sur le cycle.
_Avoid_: type de séance, format

**Effort (5 niveaux)**:
Mesure unique d'effort ressenti : léger, modéré, dur, très dur, max. Jamais de RPE chiffré visible dans l'UI.
_Avoid_: RPE, difficulté chiffrée

## Données de référence

**Bloc** (`SessionBlock`):
Unité interchangeable composant une séance (échauffement technique, 4x4, cycles pompe/récup, volume continu, poutre, descente+étirements), avec variantes et conditions de substitution.
_Avoid_: exercice, séquence

**Exercice** (`ExerciseDB`):
Mouvement individuel classifié (type, domaine du radar, équipement requis, source, difficulté). Contexte de l'agent pour composer les séances — pas un catalogue à feuilleter.
_Avoid_: exo, drill, mouvement

**Radar**:
Diagramme du grimpeur : 15 axes notés 0-5 répartis en 4 domaines (Physique, Technique, Tactique, Mental). Rempli à l'onboarding, re-notation obligatoire en fin de cycle avant de choisir le module suivant.
_Avoid_: évaluation, diagnostic, profil de performance

**Salle** (`Gym`):
Lieu de grimpe (BlocParty, Annot…) avec son état du jour saisi manuellement : fréquentation, sections fermées, Kilter disponible.
_Avoid_: gym, spot, salle de sport

**Kilter**:
Panneau d'entraînement motorisé de la salle. Son indisponibilité est un blocage classique.
_Avoid_: mur d'entraînement, board

## Carnet de croix

**Carnet de croix** (`Ticklist`):
Liste des voies réalisées (voie, lieu, date, croix ou flash, note), synchronisée avec Oblyk, export manuel vers 8a.nu.
_Avoid_: journal de grimpe, log, historique

**Croix**:
Voie réalisée sans chute après travail (redpoint).
_Avoid_: envoi, réussite, validée

**Flash**:
Voie réalisée du premier essai, sans travail préalable.
_Avoid_: à vue, OS, première tentative réussie
