# Design — App perso de suivi et planification d'entraînement escalade

Date : 2026-12-04
Auteur : Paul Bouche (brainstorming avec Vibe)
Statut : **approuvé par Paul le 2026-12-04**

## Intent et pourquoi

Paul, grimpeur 6c/7a (salle principale : BlocParty, trad à Annot), est en cycle resi (nov.-déc. 2026). Aujourd'hui il ne prend aucune note, donc il ne sait pas où il en est dans son cycle et a du mal à décider de la séance suivante. Il veut une application Vibe Studio qui :

1. suit les séances via un compte rendu rapide,
2. propose la séance du jour avec plusieurs options,
3. permet d'adapter la séance en direct quand quelque chose bloque à la salle (Kilter indisponible, salle pleine, section fermée, fatigue, météo),
4. construit un plan d'entraînement long terme (macro) en plus du court terme,
5. tient un carnet de croix et se synchronise avec Oblyk (API) et 8a.nu (export manuel).

## Objectifs

- Compte rendu de séance remplissable en moins de 30 s, sur mobile, à la salle.
- État du cycle toujours à jour (palier actuel, règles de progression appliquées automatiquement).
- Proposition de la séance du jour sous forme de 2-3 options choisables.
- Adaptation en direct : déclarer un blocage → 2-3 adaptations proposées, conformes aux règles du cycle.
- Plan macro long terme : blocs de plusieurs semaines, enchaînement des modules de cycle, jalons (lundis coach, sorties Annot).
- Radar "diagramme de grimpeur" du coach (15 axes, 0-5, 4 domaines) rempli à l'onboarding puis re-noter à chaque fin de cycle pour choisir le module suivant.
- Propositions d'exercices du ressort de l'agent (pas un catalogue à feuilleter pour Paul).
- Carnet de croix des voies (ticklist) + synchro Oblyk automatique, 8a.nu en export manuel (v1).

## Non-objectifs

- Pas de scraping de contenus de coachs payants (Lattice, Crimpd, etc.) : contraire à leurs CGU et au droit d'auteur, et fragile techniquement. La base d'exercices est alimentée manuellement, au fil de l'eau, depuis des sources légitimes : programmes du coach perso, contenus publics (articles, vidéos), littérature de référence, protocole perso.
- Pas de synchro automatique fiable avec 8a.nu (pas d'API publique officielle) : export manuel, auto en v2 si des endpoints tenables existent.
- Pas d'analyse vidéo, pas de coaching "humain" automatisé.
- V1 strictement personnelle, pas de multi-utilisateurs, pas de partage social.

## Anti-objectifs (ce qui ferait échouer l'app même si elle fonctionne)

- Devenir une corvée de saisie : si le CR prend plus de 30 s, Paul ne notera plus, et on retombe dans le problème de départ.
- Dérive des règles : le moteur de proposition/adaptation doit appliquer les règles du cycle (paliers, pompe 0-10, chutes, 48 h de récup, une seule variable à la fois), pas les ignorer.

## Contraintes

- Mobile-first : l'app s'utilise à la salle, d'une main, rapidement.
- Construit dans Vibe Studio : app = base de données + UI ; workflow/agent = décisions (proposition, adaptation).
- Oblyk : API open source ([oblyk-api](https://github.com/oblyk/oblyk-api)), synchro faisable. 8a.nu : pas d'API publique officielle.
- Source de vérité pour les règles d'entraînement : le protocole de Paul (4x4 resi, paliers 1 à complet, calibrage sur les bleus jamais les rouges, pompe 0-10, règles de chute, échauffement technique, cycles pompe/récup, règles post-sortie Annot).
- Diagnostic initial : template du coach (radar 4 domaines / 15 axes 0-5, objectifs, N max, N à vue, + et −, attentes des lundis).

## Approches considérées

- **A. App full custom** (DB + moteur de règles en dur + UI) : données très fiables, mais gros chantier, logique rigide.
- **B. Agent conversationnel seul** : très naturel, mais données en texte brut, peu exploitables (stats, radar, synchro API).
- **C. Hybride (choisie)** : DB structurée pour les données + workflow/agent pour les décisions, UI simple mobile-first. Compromis données fiables / décisions flexibles, conforme à la philosophie Vibe Studio (app = données + UI, workflow = décisions).

## Architecture et décisions prises

### Données (base de l'app)

- **Profile** : identité, objectif principal, objectifs secondaires, N max, N à vue, métier/tél, radar 15 axes 0-5 (Physique, Technique, Tactique, Mental), + et −, attentes des lundis.
- **Gym** : salles (BlocParty + autres), état du jour saisi manuellement : fréquentation, sections fermées, Kilter dispo, etc.
- **SessionBlock** : bibliothèque de blocs interchangeables (échauffement technique, 4x4, cycles pompe/récup, volume continu, poutre/suspendus, descente+étirements), chacun avec variantes et conditions de substitution.
- **ExerciseDB** : base d'exercices structurée et classifiée (nom, type, domaine du radar concerné, équipement requis, source, difficulté), destinée à ancrer les propositions de l'agent. Ce n'est pas un catalogue à feuilleter pour Paul, qui n'y pioche que très ponctuellement.
- **CycleModule** : modules (resi, force, technique, mental, etc.), chacun avec ses règles de progression et de CR.
- **PlanMacro** : blocs de plusieurs semaines, séquence de modules, jalons (coach, falaise), objectifs.
- **Seance** : prévue/réalisée, CR (palier, chutes, pompe par série, repos réels, blocages déclarés, adaptation choisie, durée).
- **Ticklist** : carnet de croix (voie, lieu, date, croix/flash, note).
- **Sync** : Oblyk (push auto via API), 8a.nu (export manuel).

### Décisions (workflow/agent)

- **Proposition de séance** : lit l'état du cycle + plan macro + contexte salle du jour → propose 2-3 options.
- **Propositions d'exercices** : du ressort de l'agent, qui s'appuie sur ExerciseDB comme contexte structuré (classification par domaine, équipement requis, source) pour composer les séances, plutôt qu'une sélection manuelle dans un catalogue.
- **Adaptation** : blocage déclaré → applique les règles de substitution du cycle → 2-3 adaptations, écrit le choix dans la séance.
- **Fin de cycle** : re-scoring du radar + CR du cycle → recommande le module suivant dans le plan macro.

### UI (mobile-first)

Écran "Séance du jour" (options + bouton adapter), écran CR rapide (< 30 s), écran adaptation (déclarer un blocage en 2 taps), écran plan macro + radar, écran carnet de croix.

### Intégrations

- Oblyk API : push des ascensions du carnet de croix.
- 8a.nu : export manuel (v1), auto en v2 si endpoints tenables.

## Ce qui reste au builder

- Schéma exact de la base de données et écrans.
- Encodage des règles du protocole resi (paliers, pompe, chutes, calibrage) dans le workflow.
- Prompts du workflow de proposition/adaptation.
- Plan de tests : cohérence des règles appliquées, CR < 30 s.
