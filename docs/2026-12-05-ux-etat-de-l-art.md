# État de l'art UX/UI — app perso de suivi d'entraînement escalade (CroixCap)

Date : 2026-12-05
Auteur : recherche Vibe pour Paul Bouche
Contexte : design doc du 2026-12-04 (`2026-12-04-app-escalade-design.md`). Profil utilisateur : grimpeur solo, mobile-first, à la salle, une main, sessions courtes, compte rendu < 30 s.

---

## Q1 — Apps existantes : pattern « accès direct à la prochaine séance + état »

### Apps d'escalade / grimpe

- **Oblyk** (open source) : centré sur le carnet de croix (ascensions, topos, analytics graphe/carte/timeline), pas sur la « prochaine séance » — le suivi d'entraînement y est absent, c'est un log de croix, pas un plan. Sources : fiche Google Play (https://play.google.com/store/apps/details?id=org.oblyk.twa), dépôt GitHub (https://github.com/oblyk/oblyk-app), comparatif (https://www.lilachbullock.com/best-climbing-logbook-apps/).
- **8a.nu / Vertical-Life** : logbook d'ascensions unifié + base de voies, pas de proposition de séance. L'app Vertical-Life embarque le logbook 8a.nu (https://www.8a.nu/news/find-your-logbook-in-the-vertical-life-app ; App Store : https://apps.apple.com/us/app/vertical-life-climbing/id710386774).
- **Crimpd (Lattice)** : « training logbook, analytics, offline logging » — décrit des séances et des plans, mais orienté catalogue de séances plutôt qu'état du cycle glanceable. Source : comparatif (https://www.lilachbullock.com/best-climbing-logbook-apps/) ; App Store Lattice (https://apps.apple.com/us/app/lattice-training-for-climbing/id1607997399) : « new plan screens for clearer training blocks », « log workouts to directly add them to your training week », semaine navigable par tap sur un jour (« Week navigator responds to day taps »).
- **Conclusion Q1 (escalade)** : aucune app grimpe mainstream n'offre le pattern « carte récap de la prochaine séance + état du cycle en un coup d'œil ». Les apps de grimpe sont soit des logbooks de croix (Oblyk, 8a.nu), soit des catalogues de plans (Crimpd/Lattice). Le pattern recherché vient des apps de fitness généralistes.

### Apps de fitness généralistes (le pattern pertinent)

- **Strong** : écran d'accueil = tableau de bord avec date du jour + raccourci direct vers l'entraînement (« Home rolls over to the new day on its own », bandeau semaine) — pattern « aujourd'hui » glanceable. Source : doc officielle Strong & Fit (https://strongandfit.app/help/getting-started/app-basics/). Redesigns documentés : https://medium.com/@hwaijunyap/ui-ux-case-study-strong-workout-app-redesign-fbc22afbada65.
- **Hevy** : « Log weights, reps, duration, and RPE in seconds without breaking the flow of your sets. See last session's weights and reps for every exercise, right where you need them » — la prochaine séance/pré-remplissage est affiché in-situ. Source : App Store (https://apps.apple.com/us/app/hevy-workout-tracker-gym-log/id1458862350) ; comparatif (https://www.sensai.fit/blog/hevy-vs-strong-2026) : « both let you tap a set to confirm, both auto-fill weight and reps from your previous session ».
- **Gentler Streak** (Apple Design Award) : home glanceable centrée sur l'état du jour (streak, readiness) plutôt que sur une liste de tâches — le « badge d'état » plutôt que le bouton. Source : recherche « Gentler Streak home screen Apple Design Award » (apps.apple.com fiche Gentler Streak).
- **Apple Fitness+** : pendant la séance, métriques en temps réel lisibles d'un coup d'œil, Burn Bar. Source : Apple Support (https://support.apple.com/en-gb/guide/fitness-plus/apdf8a229f34/ios).

**Pattern commun retenu** : écran d'accueil = 1 carte « séance du jour » (titre + 1 CTA « commencer ») + 1 indicateur d'état (jour du cycle / récup restante / streak), plutôt qu'une liste d'items à parcourir.

---

## Q2 — Pattern « chat + home glanceable » (hybride conversationnel + tableau de bord)

- **Apple HIG — Sheets** : « A sheet helps people perform a scoped task that's closely related to their current context […] before returning to the parent view » ; en iOS une sheet peut être **non modale** (l'utilisateur interagit avec la vue parente sans la fermer). Un chat peut donc vivre dans une sheet/bottom-sheet qui s'ouvre par-dessus la home sans perdre le contexte. Source primaire : https://developer.apple.com/design/human-interface-guidelines/sheets (« Display only one sheet at a time from the main interface »).
- **Material Design 3 — Bottom sheets** : « Bottom sheets show secondary content anchored to the bottom of the screen. There are two types: standard and modal » ; le modal « must be interacted with or dismissed […] suitable for a menu […] to help people focus on their available choices », le standard « is great for use cases where you need to interact with both the bottom sheet and main UI region ». Source primaire : https://m3.material.io/components/bottom-sheets/guidelines et /accessibility. Exemples de référence cités par la communauté : Apple Maps / Spotify utilisent des bottom sheets non modales avec snap points (https://www.eleken.co/blog-posts/bottom-sheet-ui ; implémentation iOS 15 : https://sarunw.com/posts/bottom-sheet-in-ios-15-with-uisheetpresentationcontroller/).
- **Hybride chat + dashboard** : consensus des articles de design 2025-2026 — l'interface conversationnelle ne remplace pas l'UI structurée, elle la complète (« prompt-driven interfaces alone won't replace structured UI, they'll complement it ») ; dans la conversation, remplacer le texte libre par des composants contextuels (cartes, choix, sliders) quand une saisie structurée est nécessaire. Sources : https://www.theskinsfactory.com/uiux-design-blog/ai-ui-design ; https://gapsystudio.com/blog/conversational-ui-design/ ; https://multitaskai.com/blog/chat-ui-design/ (« hybrid layouts »).
- **Règles pratiques qui en découlent** : home glanceable toujours visible (chat jamais en plein écran permanent), chat en overlay/bottom-sheet à 1 geste, une seule sheet à la fois (HIG), actions fréquentes (séance du jour, CR) accessibles sans passer par le chat via des quick actions / carte récap.

---

## Q3 — Enregistrement rapide (< 30 s), mobile, une main

- **Touch targets** : Apple HIG — minimum ~44×44 pt pour les zones tactiles (repris par Nielsen Norman Group : « minimum tap targets should be around 44×44 CSS pixels — larger for primary CTAs », https://parachutedesign.ca/blog/thumb-zone-ux/). Material Design 3 — **48×48 dp minimum**, y compris pour les chips (« Chips must also have a minimum 48dp target size », https://m3.material.io/components/chips/guidelines ; structure/accessibilité : https://m3.material.io/foundations/designing/structure).
- **Thumb zone / une main** : étude de Steven Hoober (UXmatters, 2013, 1 333 observations) : ~49 % des usages mobiles se font à une main, le pouce en pointe principale ; les CTAs primaires doivent être dans la zone basse/centrale de l'écran. Sources : https://ulric.studio/insights/mobile-first-one-thumb ; https://timgraf.com/ux-design/designing-for-the-thumb-zone-a-modern-guide-to-mobile-ux-that-respects-human-anatomy/ ; synthèse NN/g : https://parachutedesign.ca/blog/thumb-zone-ux/.
- **Saisie minimale / defaults intelligents** : pattern documenté chez Hevy/Strong — « tap a set to confirm », auto-fill des poids/reps de la séance précédente, timer de repos automatique : la saisie se réduit à valider/ajuster, pas à ressaisir. Sources : https://www.sensai.fit/blog/hevy-vs-strong-2026 ; App Store Hevy (https://apps.apple.com/us/app/hevy-workout-tracker-gym-log/id1458862350) (« log in seconds without breaking the flow »).
- **Chips / boutons rapides** : Material 3 chips avec cible 48 dp (lien ci-dessus) — adaptés aux choix binaires/ternaires du CR (palier atteint, pompe, blocage oui/non).
- **Voice** : Apple Dictation disponible « anywhere you can type it », clavier et dictée combinables. Source : Apple Support (https://support.apple.com/guide/iphone/dictate-text-iph2c0651d2/ios). Pertinent en fallback pour la note libre du CR, pas comme saisie principale à la salle (bruit).

---

## Q4 — Recommandations « in-session » (lisibilité à la salle / en mouvement)

- **Apple HIG — Workouts (pattern officiel)** : « Large buttons that control the in-progress session — such as Pause, Resume, and End — appear on the leftmost screen. Metrics and other data appear on a dedicated screen that people can read at a glance. […] Make sure text is legible for when people are in motion. » Sources primaires : https://developer.apple.com/design/human-interface-guidelines/patterns/workouts et https://developer.apple.com/design/human-interface-guidelines/workouts. → gros boutons de contrôle séparés des métriques, lisibles en mouvement.
- **Contraste** : Apple HIG Dark Mode — « At a minimum, make sure the contrast ratio between colors is no lower than 4.5:1. For custom foreground/background colors, strive for 7:1, especially in small text » (https://developer.apple.com/design/human-interface-guidelines/dark-mode ; aussi HIG Accessibility : vérifier le contraste en Dark Mode, https://developer.apple.com/design/human-interface-guidelines/accessibility). Material 3 — rôles de couleur avec 4.5:1 pour texte/icônes (https://m3.material.io/styles/color/roles), thèmes dark tone-based à bon contraste (https://m3.material.io/blog/tone-based-surface-color-m3).
- **Soleil / extérieur** : bonnes pratiques reconnues — contraste élevé, tailles de police grandes (UX Stack Exchange : https://ux.stackexchange.com/questions/134227/what-are-the-best-practices-to-design-user-interfaces-that-are-going-to-be-used-under-direct-sunlight). Pour une salle intérieure, le mode sombre à haut contraste reste le choix par défaut (gym souvent peu éclairé, écran vu de biais).
- **Live Activities / glanceable hors app** : la séance en cours visible sur écran verrouillé (iOS Live Activities ; Android via notification persistante). Source : https://www.designyourway.net/blog/fitness-app-design/.

---

## Recommandation pour CroixCap

1. **Home = 1 carte « Séance du jour » + 1 badge d'état**, jamais le chat en plein écran. La carte affiche les 2-3 options proposées + CTA « Commencer » ; le badge affiche palier actuel + récup restante (pattern Strong/Hevy/Gentler Streak, Q1). Le chat s'ouvre en **bottom-sheet non modale** au-dessus (Apple HIG Sheets, M3 bottom sheets, Q2) — Paul consulte l'état sans ouvrir le chat, discute sans perdre la séance de vue.
2. **CR en flux à choix, pas en formulaire** : puces/chips 48 dp (M3) pour palier/pompe/blocage, valeurs pré-remplies par défaut (dernier palier, pompe estimée), un gros CTA « Valider » en thumb zone basse (44 pt min iOS, Hoober thumb zone, Q3) → objectif < 30 s, 1 main.
3. **Écran séance en cours façon Apple HIG Workouts** : métriques sur un écran dédié lisible d'un coup d'œil, gros boutons d'action (série suivante, blocage, fin) séparés, contraste ≥ 4.5:1 (7:1 visé), dark mode par défaut (Q4).
4. **Blocage = 2 taps maximum** : bouton « Quelque chose bloque » en thumb zone → bottom-sheet avec 2-3 chips d'adaptation proposées par l'agent (Q2 + Q3), le choix s'écrit dans la séance sans saisie texte.
5. **Règle d'or hybride** : toute info du chat (séance proposée, état du cycle, adaptation) doit exister aussi sous forme de carte/bague glanceable sur la home — le chat reste un accélérateur, jamais le seul point d'accès (Q2, sources theskinsfactory/gapsystudio).
