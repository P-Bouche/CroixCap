# Lieux connus — équipement et méthode de cotation

Source pour le seed des `Gym` (salles uniquement) et pour la règle de calibrage du protocole (bleus jamais rouges) quand un lieu n'a pas de cotation par couleur. À compléter par Paul au fil des lieux fréquentés.

## Salles (entités `Gym`)

| Salle | Équipement | Cotation | Confiance |
|-------|-----------|----------|-----------|
| BlocParty | Kilter disponible | Par couleur (bleus = référence du calibrage) | Confirmé (seed + protocole) |

## Falaises (pas des `Gym` — le blocage « météo » s'y applique)

| Falaise | Type | Équipement | Cotation | Confiance |
|---------|------|-----------|----------|-----------|
| Annot | Trad, extérieur | Aucun | Cotation falaise classique (font), pas de couleur | Confirmé (design) |

Règle induite : tant que `Gym` n'a pas de champ `systeme_cotation`, le workflow ne peut pas savoir si « calibré sur les bleus » a un sens dans la salle — d'où le ticket T4 (champ `systeme_cotation` + branche dans `propose_session`).
