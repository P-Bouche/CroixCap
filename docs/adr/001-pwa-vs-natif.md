# ADR 001 — PWA mobile-first, natif uniquement sur besoin matériel précis

## Décision

CroixCap est une **PWA mobile-first sur le stack web existant**. Le natif (app store) reste une option, envisagée uniquement si un besoin matériel précis apparaît plus tard. Périmètre hors ligne exact : la saisie en séance et la consultation du protocole fonctionnent sans réseau, la synchronisation part en tâche de fond au retour du réseau. L'écran téléphone est la cible première, le desktop est secondaire.

## Fondement

Cette décision fonde le paragraphe **« Plateforme — résolu »** de la section « Décisions de fonctionnement » du contrat de vision (`docs/PRODUCT.md`, grill du 10 décembre 2026) : « PWA mobile-first sur le stack web existant, le natif restant une option si un besoin matériel précis apparaît plus tard. Périmètre hors ligne exact : la saisie en séance et la consultation du protocole, synchronisation en tâche de fond au retour du réseau ; l'écran téléphone est la cible première, le desktop est secondaire. »

## Conséquences

- Aucune dépendance native (caméra spécifique, capteurs, notifications push natives) ne doit être introduite sans rouvrir cette ADR par une modification explicite de `docs/PRODUCT.md`.
- Le critère « utilisable à une main, saisie en séance » (cibles ≥ 48 px, zone basse de l'écran) s'applique à la PWA sur mobile.
