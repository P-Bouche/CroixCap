# CroixCap : réalignement produit

## Constat

L’appli a dérivé vers une structure à sous-menus. La vision initiale était une interface conversationnelle : la page principale propose la prochaine séance (en fonction du programme et de l’historique, éventuellement en posant des questions), avec un champ de texte en dessous pour interagir.

**Cause de la dérive** : les vagues de travail successives optimisaient la structure existante sans contrat de vision écrit. Sans document d’ancrage, chaque itération améliore localement et l’ensemble s’écarte du cap. Le correctif est double : écrire le contrat, et le faire respecter par toutes les vagues futures (agents y compris).

## Vision d’ensemble, en une phrase

À l’ouverture : **une proposition de séance, et un champ de texte**. Tout le reste est accessible mais relégué en second plan.

## Contrat de l’écran principal

L’écran principal contient trois éléments, dans cet ordre :

1. **Carte « prochaine séance »** : palier proposé, stations, repos, durée, salle. Générée à partir du programme et de l’historique. Modifiable d’un geste (palier +/-, salle).
1. **Champ de texte** : point d’entrée universel. Les 4 intentions ci-dessous y sont traitées.
1. **Accès discret** au reste (historique, cycle, profil) : en dessous, jamais en navigation de premier niveau.

**Anti-contrat** (interdit par la vision) : aucun parcours utilisateur ne doit exiger un sous-menu pour les actions du quotidien. Si une action fréquente n’est pas atteignable depuis l’écran principal en un geste ou une phrase, elle est un bug de conception.

## Les 4 intentions du champ texte

Chaque intention produit un **effet visible et réversible** sur la carte ou les données, pas seulement une réponse en texte.

| L’utilisateur écrit | Effet attendu |
| — | — |
| « Je suis en forme / crevé / avant-bras lourds » | La carte s’ajuste (palier, repos, volume) et montre ce qu’elle a changé et pourquoi. |
| « Je vais à [salle] ce soir » | Recalcul de la séance sur le profil de la salle : repères couleurs, matos disponibles. Si la salle est inconnue, l’app pose **2-3 questions ciblées** et construit le profil pour la prochaine fois. |
| « J’ai fait [description de séance] sans l’app » | Le texte est converti en séance structurée, montrée pour validation avant enregistrement. |
| « CR de la séance en cours » (chutes, pompe, ressenti) | Ajustement en direct selon les règles du protocole : chute en série 1-2 = redescendre d’un cran sans négocier ; pompe ≥ 8/10 au départ d’une série = repos allongé ; une seule variable changée à la fois. |

Détail d’implémentation pour les 2 premières intentions : les règles de décision existent déjà (paliers, seuils de pompe, signaux de fatigue) ; la conversation n’est pas le moteur d’entraînement, elle est son interface.

Recherche de matériel sur le net (intention salle) : à traiter en dernier recours. La recherche web sur l’équipement d’une salle est peu fiable ; le mécanisme principal est le profil de salle appris par questions successives, mis à jour à chaque visite réelle.

Règles UX de la couche conversationnelle

Deux **couches par réponse, toujours : la carte porte l’état** (ce qui change dans les données, vérifiable, éditable) ; **le texte porte le raisonnement** (pourquoi cet ajustement, question posée, commentaire de coaching). Le retour texte est un canal de première classe : c’est lui qui explique, rassure et fait vivre le dialogue, la carte seule est muette. Dosage : 1 à 3 phrases par défaut, l’explication longue se déplie sur demande ; le texte ne remplace jamais la carte quand des données changent.
**Transcript visible : l’échange texte reste affiché à l’écran principal** comme couche de provenance ; on peut relire ce qu’on a dit et ce que l’app a répondu, et chaque affirmation de l’app se rattache à la carte qu’elle a modifiée.
**Réversibilité : tout ce que le texte modifie est annulable**, et l’historique des modifications est visible.
**Honnêteté : l’app n’invente jamais de données** (météo d’une salle, niveau, volume) ; ce qu’elle ne sait pas, elle le demande.
**Capture en séance : deux canaux complémentaires, jamais concurrents. Le formulaire pour le mesurable** (chutes, score de pompe, repos réels) : 3 gestes, normalisé, comparable d’une séance à l’autre. **Le texte libre pour les sensations fines** (sur-grip, pieds qui glissent, motivation, douleur, ressenti d’un bloc précis), proposé après chaque série et à la fin, ancré au moment (série, station, bloc) pour ne pas perdre la résolution. Le texte est traité comme une donnée : l’app en extrait des signaux récurrents, et un motif présent sur 3 séances déclenche la règle correspondante du protocole (sur-grip répété = signature de calibrage trop dur, redescendre d’un cran). La comparabilité vient du formulaire, la richesse vient du texte.
**Signal de faim : si l’utilisateur écrit deux fois la même demande d’information, c’est un écran manquant à créer**, pas une question à re-répondre.

## Le formulaire de séance : moteur générique, invariants UX

## Le formulaire n’est pas un écran « resi ». C’est un moteur piloté par une grille de saisie par type d’entraînement (resi, force, technique, endurance, continuité...). Le type déclaré dans la proposition de séance détermine ce qui se mesure, à quel moment, et selon quelles règles d’adaptation. Ajouter un type = écrire une grille de données, jamais modifier le formulaire. C’est la garantie anti-dérive côté code autant que côté produit.

**Invariants UX, valables pour tous les types. Le contexte de saisie dicte tout** : pendant la séance, une main, chrono en cours, attention réduite. Toute friction au-delà de 3 gestes par étape sera contournée par l’utilisateur, et une donnée non saisie est une donnée perdue.

- **Ordre chronologique, pas catégoriel : la grille déclare le moment de chaque mesure** (au départ / pendant / à la fin), le formulaire suit le déroulé réel de la séance.
- **Zéro clavier pour les valeurs : les mesures sont des cibles tapables ou des compteurs**. Cibles ≥ 48 px, zone basse de l’écran (zone pouce), utilisable à une main.
- **Défauts pré-remplis depuis la carte : la structure de séance validée** (contenu, format, repos) est pré-remplie. On confirme, on ne ressaisit jamais le plan.
- **Le chrono reste visible pendant toute la saisie : le formulaire ne masque jamais le temps restant**, aucune vue plein écran.
- **Correction tolérée, confirmation interdite : un tap erroné se corrige en tapant la valeur voisine** ; jamais de modale « êtes-vous sûr ? » au milieu d’une série. Retour haptique discret à chaque saisie, pas de popup.
- **Hors ligne d’abord : la saisie fonctionne sans réseau**, la synchronisation part après, silencieuse.
- **Test en conditions réelles : la validation finale se fait à la salle**, en fin de séance, pas derrière un bureau.

**Ce qui varie par type : le contenu de la grille**, en quatre entrées : (1) les mesures, (2) leur moment de saisie, (3) les signaux de sensations fines à écouter, (4) les règles d’adaptation. La typologie et les valeurs par défaut proviennent d’une analyse de la littérature d’entraînement en escalade (systèmes d’énergie de Lattice, catégories de séances et schéma de saisie de Crimpd, tests validés recensés par la revue scientifique Frontiers) ; le détail et les sources sont dans le rapport « Typologie des entraînements d’escalade selon la littérature ».

| Type | Mesures et moments | Signaux fins | Règles d’adaptation |
| — | — | — | — |
| Endurance de force (puissance-endurance, dont la resi actuelle, grille de référence) | Pompe 0-10 au départ de chaque série ; chutes par série ; repos réels chronométrés ; effort par série | Sur-grip, pieds qui glissent sur du facile | Règles du protocole resi : chute en série 1-2 = un cran vers le bas sans négocier ; pompe ≥ 8 = repos allongé ; une seule variable à la fois |
| Capacité aérobie (continuité) | Durée de grimpe continue ; pompe stable ressentie (cible 2-4/10, relevée début/milieu/fin) ; récupérations | Pompe qui grimpe sur du facile ; récupération lente | Si la pompe dépasse la cible, niveau en dessous ; calibrer pour tenir la durée cible |
| Force maximale (doigts, traction) | Charge ajoutée ou % du poids de corps, durée de suspension par essai ; effort par série, saisi à froid | Douleur tendineuse (à distinguer de la fatigue) ; glissement de prise | Toujours frais ; progression conservatrice ; douleur = arrêt, pas ajustement |
| Puissance (alactique) | Réussite/échec par répétition ; qualité de contact ; volume faible, saisi à froid | Explosivité qui se dégrade (mouvements moins nets) | Stop quand la qualité baisse, pas quand l’échec s’accumule ; jamais sous fatigue |
| Technique | Réussite de l’exercice par bloc (pieds silencieux, grimpe ralenti...) ; indicateur « re-regard du pied » en fin de circuit ; auto-évaluation qualité | Qualité de mouvement dégradée sous fatigue (baromètre pieds silencieux / sans magnésie) | Si la qualité régresse pendant les circuits, baisser l’intensité |
| Conditioning (renforcement, mobilité, antagonistes) | Exercices, séries × répétitions, charge, effort ; en fin de séance ou jour de repos | Douleur articulaire (≠ courbature) ; forme qui se dégrade | Qualité d’exécution avant la charge |
| Séance libre (open climbing, et format des séances faites sans l’app) | Tentatives ; niveau moyen ; angle de mur ; effort global en 5 niveaux (Easy à Max) ; note libre | Tout ce que l’utilisateur écrit : analysé par la couche conversationnelle | Pas de règle propre : alimente la proposition de séance suivante |

**Gouvernance des grilles : les valeurs ci-dessus sont des défauts issus de la littérature** ; l’ajustement au protocole personnel relève de la décision du propriétaire du produit (la grille resi est la sienne et prime). Aucune vague de code n’implémente un type avant que sa grille soit validée dans ce document : un type sans grille validée est hors périmètre, l’agent ne l’invente pas. Une séance réelle peut enchaîner plusieurs grilles (échauffement technique + 4x4 + volume continu) : la saisie suit l’ordre chronologique, la grille change avec la phase.

## Mise en place du protocole personnel : questionnaire initial et état des lieux

## Le protocole personnel n’est pas écrit à la main dans un fichier : l’app le construit avec l’utilisateur, en trois temps. C’est le mécanisme qui instancie la couche personnelle de la base (littérature = défauts, tests = calibrage, données perso = priorité).

**Temps 1, questionnaire initial (conversation guidée, 10-15 min, chez soi au calme). Le modèle papier est le canvas utilisé par le coach du club** : identité et métier, objectif principal, objectifs secondaires, « mes + / mes − », et le diagramme de grimpeur. Transposition :

- **Le structuré, à taper : identité et métier** (le métier impacte la récupération et les disponibilités), disponibilités hebdomadaires réelles, salles et matériel accessibles, niveau max/flash en bloc et voie, santé ; et le cœur du diagramme : quatre axes, **physique, technique, tactique et mental, chacun décliné en sous-qualités notées 0 à 5 au tap** (physique : gainage, force doigts, force bras, souplesse ; technique : pose de pied, répertoire gestuel, placement devers, concentration ; tactique : lecture, rythme, prise de décision, relâchement ; mental : engagement, confiance en soi, combativité). Une sous-qualité à la fois, jamais un mur de champs ; chaque réponse est modifiable après coup.
- **La conversation, pour ce qui se raconte : objectif principal borné dans le temps**, objectifs secondaires, « mes + / mes − », « ce que je recherche », contraintes familiales et professionnelles, préférences, appréhensions.
- **La sortie est un artefact visible : « mon profil de grimpeur »**, le radar à quatre axes, versionné dans l’app.
- **Le croisement clé avec le Temps 2 : le radar est auto-évalué, l’état des lieux le mesure**. L’app affiche les deux : force des doigts auto-notée contre % du poids de corps mesuré. L’écart entre les deux est une information en soi (sous-estimation, surestimation), et il étalonne la perception pour l’autorégulation.
- Les axes tactique et mental, de première classe dans le canvas du club, le sont aussi dans le profil dès le jour 1, même si les grilles d’entraînement ne les couvrent pas encore : ils alimentent le profil et la conversation, en attendant la décision sur une grille dédiée (question ouverte des rapports).

**Temps 2, état des lieux (séance de test guidée). Une séance dédiée à la salle**, guidée par l’app avec chrono intégré : échauffement standard, suspension maximale sur prise 20 mm (exprimée en % du poids de corps), test d’endurance intermittente (suspensions 7 s : 3 s jusqu’à l’échec), repère de niveau sur bloc/voie. Les résultats sont comparés aux repères de population (modèles type Lattice « My Fingers ») pour situer le niveau, sans jugement.

**Temps 3, le protocole généré : visible, éditable, versionné. L’app produit « mon protocole »** : niveau de départ, objectif daté, calendrier hebdomadaire réel, modèle de cycle (périodisation non linéaire), valeurs personnalisées des grilles, contraintes dures (délais tendons, règles paliers). L’utilisateur valide, ajuste, refuse. Le protocole est un artefact de première classe dans l’app : visible, versionné, jamais implicite. Chaque valeur affiche sa provenance : défaut de littérature, résultat de test, ou choix personnel ; en cas de conflit, le choix personnel gagne.

**Règles anti-dérive de l’onboarding :**

- **« Je ne sais pas encore » est toujours une réponse valide** : l’app pose alors un défaut marqué provisoire, *à remplacer* plus tard.
- **Aucun champ du questionnaire n’est requis pour utiliser le quotidien** : l’app démarre avec des défauts, l’onboarding affine. On ne retient pas l’utilisateur captif d’un formulaire.
- **L’état des lieux se refait périodiquement (rituel de test)** : le protocole est vivant, recalibré par les tests, jamais figé à son état initial.
- Le questionnaire et l’état des lieux sont deux canaux distincts, comme le formulaire et le texte en séance : le structuré pour ce qui se tape, la conversation pour ce qui se raconte.

## Décisions de fonctionnement (grill du 10 décembre 2026, toutes résolues)

## Chaque point ci-dessous a été tranché avec l’utilisateur, question par question. Aucun agent ne peut les ré-ouvrir tacitement : une remise en question doit passer par une modification explicite de ce document.

**Le cycle type CroixCap — résolu, revu le 10 déc. : deux échelles de temps explicites. Le bloc : 6 semaines, une dominante prioritaire (par exemple resi, puis force), les autres systèmes physiques maintenus en entretien à dose réduite (1 séance/semaine ou intégrée à l’échauffement). Le macrocycle : 2 blocs de 6 semaines (12 semaines), borné par l’objectif daté, avec le rituel de test à chaque fin de bloc.** Aligné sur le standard de l’industrie (plans complets de 12 semaines chez Power Company Climbing et Lattice) ; 6 semaines est la borne basse des gains de force documentés, compensée par la régulation non linéaire. Technique, mental et tactique ne se périodisent pas : ils se travaillent en continu, intégrés aux séances ; seuls les 4 axes physiques tournent en blocs (force, puissance, endurance de force, capacité aérobie), la séquence s’étalant sur plusieurs macrocycles (échelle de saison) selon l’objectif daté et le radar, l’app proposant la dominante prioritaire de chaque bloc et l’utilisateur la validant (point 4). Volume hebdomadaire flexible (1 à 3 séances, ou sortie falaise, selon contraintes pro et perso).
**Règles de régulation quotidienne — résolu : mesure unique d’effort en 5 niveaux (léger, modéré, dur, très dur, max), jamais de RPE chiffré visible dans l’UI.** Règles par défaut, marquées « réglables » : force (marge : effort « dur » ou moins sur la dernière série, deux séances de suite → +1 incrément de charge ; échec avant la fin des essais → charge maintenue ; douleur → arrêt) ; puissance (tout réussi avec qualité deux séances de suite → +1 répétition ou difficulté supérieure ; qualité qui se dégrade → fin de séance) ; capacité aérobie (pompe ≤ cible sur toute la durée → +5 min ou +1 niveau ; au-dessus de la cible → niveau en dessous).
**Rituel de test — résolu (idéal, jamais requis) : cible = un état des lieux complet en fin de chaque bloc de 6 semaines (semaine allégée, à froid)** : suspension max 20 mm (% poids de corps) + endurance intermittente 7 s : 3 s jusqu’à l’échec + repère niveau boulder. L’app le propose au meilleur créneau mais le rend skippable sans pénalité ; les mesures partielles ou opportunistes sont acceptées (une donnée vaut mieux que rien : une suspension max isolée, un repère flash seul) ; sans 20 mm en salle, la poutre du domicile le même jour. En cas d’absence prolongée de test, les cycles changent « non recalibrés » : la régulation continue sur les données de séances seules, avec une confiance réduite explicitement affichée.
**Fin de bloc et dominante suivante — résolu : la fin d’un bloc est la date (6 semaines)**, jamais le ressenti, pas de prolongement tacite ; la semaine 6 est allégée et accueille le test si possible ; la dominante suivante est proposée par l’app (objectif daté, tests, historique) et validée par l’utilisateur ; sans compétition, l’objectif daté fait office de cap, et les semaines précédant une échéance (falaise, projet) penchent vers la spécificité.
**Absorption des imprévus — résolu : le plan s’exprime en cible de séances par bloc (ex. 10-12 sur 6 semaines)**, jamais en planning fixe jour par jour ; une semaine à 1 séance est une semaine normale ; une séance sautée est perdue, jamais rattrapée (les délais tendons priment, pas de double séance compensatoire) ; vacances : pause explicite, date de fin décalée, pause marquée dans le protocole ; douleur/blessure : l’app n’interprète jamais un symptôme, propose un mode entretien (grille allégée ou pause) et renvoie au corps médical/coach ; reprise au dernier niveau mesuré avant l’interruption, une à deux séances d’ajustement avant de remonter.
**Autonomie de l’app — résolu : l’app ajuste seule tout ce qui est réversible et contenu dans la séance en cours** (allonger un repos, réduire une série, arrêter plus tôt sur signal de fatigue) ; toute écriture dans le protocole (palier, charge, dominante, calendrier, grille) est une carte « proposition » exigeant une validation explicite, en un geste, jamais appliquée tacitement. L’app pilote le micro (la séance), l’utilisateur valide le macro (le plan).
**Historique rétroactif — résolu : pas d’import structuré** ; le champ texte comme format universel d’entrée : récit en vrac de l’historique, structuration par l’app, validation avant écriture ; un export Oblyk manuel éventuel suit le même chemin (coller → analyser → valider). L’historique approximatif mais honnête prime sur un import précis jamais fait.
**Séance falaise et séance libre — résolu : pas de grille dédiée** ; la séance libre se classe sur deux axes indépendants : le lieu (salle, ou falaise : trad, sportive, grande voie, bloc extérieur) et le régime (volume tranquille, à vue/flash, travail de projet, chaînage). Le couple lieu × régime détermine l’impact sur le cycle : travail de projet ≈ stimulus puissance, grande voie à vue ≈ endurance réelle, circuit tranquille ≈ volume aérobie ; seul le sous-type trad déclenche les règles perso (compte comme séance longue, récup 72 h avant-bras, météo 48 h grès, rocher humide interdit). Saisie commune enrichie du contexte (voie/secteur, conditions, ressenti). Terme « régime » à figer dans le GLOSSARY du dépôt.
**Mental et tactique — résolu : suivi complet (radar, signaux fins, notes de séance) + suggestions d’exercices** quand un axe du radar est faible ou qu’un signal récurrent apparaît (confiance avant projet, engagement en sortie). Les suggestions sont conversationnelles, sans grille ni progression automatisée ; la bibliothèque d’exercices est écrite ou validée par l’utilisateur et son coach de club, jamais inventée par l’agent. Décision d’une vraie grille reprise après le premier cycle complet.
**Plateforme — résolu : PWA mobile-first sur le stack web existant, le natif restant une option si un besoin matériel précis apparaît plus tard.** Périmètre hors ligne exact : la saisie en séance et la consultation du protocole, synchronisation en tâche de fond au retour du réseau ; l’écran téléphone est la cible première, le desktop est secondaire.

## Isolation de la couche modèle (règle de structure, ajoutée le 10 déc. 2026, après les vagues 0-5)
## 
## Le raisonnement conversationnel dépend d’un modèle IA ; le reste de l’app, non. Règle : toute la couche IA passe par une interface unique de fournisseur (provider), avec trois implémentations : cloud (défaut), local (WebGPU/WebLLM dans la PWA, modèle à poids ouverts type Ministral, en secours hors ligne, non implémenté à ce stade : stub explicite), dégradé (aucun texte généré, la carte seule reste fonctionnelle, message honnête « texte indisponible hors ligne »). « Quel modèle, où » est une question de configuration, jamais une réécriture. Le cœur déterministe (règles des grilles, paliers, protocole, carte) fonctionne sans aucune couche IA. Les erreurs éventuelles d’un petit modèle local sont tolérables : la validation explicite avant écriture (décisions 6 et 7) reste identique quel que soit le fournisseur, c’est elle qui corrige, pas la confiance dans le modèle.

## Oblyk : sorti du périmètre

## Pas d’API disponible actuellement ; l’intégration redevient envisageable le jour où une API s’ouvre. L’entrée « séance faite sans l’app » en texte libre couvre le besoin au quotidien. Ne pas garder de demi-intégrations mortes dans l’UI (bouton import non fonctionnel = dette visuelle) : retirer l’accès, garder le code archivé si souhaité.

## Découpage en vagues (workflow issues existant)

**Vague 0, ancrage : déposer ce document dans le dépôt (ex. `docs/PRODUCT.md`) et le référencer dans `AGENTS.md`** : « toute vague doit citer le contrat de vision et démontrer qu’elle ne le viole pas ». Tri du backlog existant contre le contrat (décision du 10 déc., pas de reset ni d’exécution à l’aveugle) : chaque issue ouverte est classée en trois destinations, sert la vision → rangée dans la vague correspondante ; contredit le contrat → réécrite en citant la règle violée ; hors vision → fermée avec le label « hors-contrat » et une raison, jamais supprimée silencieusement. Le tableau issue → destination est produit dans l’issue « Vague 0 ». Une issue de re-alignment ouvre la séquence.
**Vague 1, pivot écran principal : carte prochaine séance + champ de texte** ; les sous-menus existants passent derrière un accès unique. Rien n’est supprimé à ce stade, tout est rétrogradé.
**Vague 2, intentions 1 et 2 : forme et salle**, avec effet visible sur la carte et profils de salle appris par questions.
**Vague 3, intentions 3 et 4 : séance hors app (validation avant enregistrement) et CR en cours** (règles du protocole appliquées).
**Vague 4, protocole personnel : questionnaire initial, état des lieux guidé, génération du protocole visible et versionné**, première boucle complète test → proposition → retour de séance → recalibrage.
**Vague 5, élagage et audit : suppression des écrans sans usage réel**, puis passe UX sur le nouveau parcours (skill ux-audit, grille orientée parcours conversationnel : chaque intention aboutit-elle à un effet visible, réversible et honnête ?).

## Critère de réussite, mesurable

## À la fin de la vague 3, le scénario suivant doit tenir sans jamais quitter l’écran principal : ouvrir l’app, signaler sa forme, changer de salle, voir la séance se recalculer, la faire, en donner le CR, la retrouver validée au retour. Chaque étape : un geste ou une phrase, un effet visible, un retour en arrière possible.
