# Lieux connus — équipement et méthode de cotation

Source pour le seed des `Gym` (salles uniquement) et pour la règle de calibrage du protocole (bleus jamais rouges) quand un lieu n'a pas de cotation par couleur. À compléter par Paul au fil des lieux fréquentés.

## Salles (entités `Gym`)

Vocabulaire de cotation repris d'Oblyk (`GymLevel` : `level_representation` + `grade_system`) : **représentation** = `couleur` (hold/tag) ou `grade` ; **échelle** = `french`, `usa_bouldering`, etc. Champ `n_max` optionnel : max en salle, qui peut différer du max falaise et d'une salle à l'autre (repli : `Profile.n_max`).

| Salle | Équipement | Représentation | Échelle | N max salle | Confiance |
|-------|-----------|---------------|---------|------------|-----------|
| BlocParty | Kilter disponible | couleur (bleus = référence du calibrage) | french | = Profile.n_max (7a) | Confirmé (seed + protocole) |

## Domicile — équipement perso (pas un `Gym`)

| Équipement | Disponibilité | Contexte |
|------------|---------------|----------|
| Poutre (hangboard) | à partir de Noël 2026 | bloc « poutre/suspendus » du design ; à intégrer comme équipement dispo à domicile dans le plan macro (jalon) |

## Falaises (pas des `Gym` — le blocage « météo » s'y applique)

| Falaise | Type | Équipement | Représentation | Échelle | N max falaise | Confiance |
|---------|------|-----------|---------------|---------|---------------|-----------|
| Annot | Trad, extérieur | Aucun | grade | french | à renseigner (≠ max salle) | Confirmé (design) |

Règle de calibrage actée (refinement 2026-12-07) : **pas un pourcentage** — un **nombre de cotations sous le max du lieu** (ex. « N max − 2 » pour du 4x4, « N max − 1 » pour du double voie — exemples de Paul, à valider). Le max de référence est celui du lieu (`Gym.n_max` ou `Profile.n_max` en repli ; falaise = son propre max). Le nombre `k` dépend de l'**exercice** (et indirectement du cycle) : il vit sur chaque entrée `ExerciseDB` (champ `cotations_sous_max` **signé** : négatif = N−k, positif = N+k — ex. 4x4 ≈ N−2/N−3, force max ≈ N à N+1), jamais en constante globale du code. Valeurs issues de `docs/recherche-calibrage-cotations.md` (audit littérature, 2026-12-07), à valider avec le coach. Tant que `Gym` n'a pas ces champs, le workflow ne peut pas savoir si « calibré sur les bleus » a un sens dans le lieu visité — d'où le ticket T4.
