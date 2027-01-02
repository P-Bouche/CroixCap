/**
 * Actions d'adaptation de chaque famille — union discriminée Zod par `type` (Lot 1a, ticket #92).
 *
 * Miroir exact de `packages/py/db/src/db/contrats/actions.py`. Les actions sont les règles
 * d'adaptation de la table des grilles de `docs/PRODUCT.md`, encodées telles quelles : chaque
 * action déclare LA seule variable qu'elle change (« une seule variable à la fois ») et ses
 * paramètres sont contraints par la règle elle-même (série 1-2, seuil pompe 8/10, pompe au-dessus
 * de la cible…). Le discriminateur est `type` (unique par action) ; chaque action porte sa
 * `famille`.
 */

import { z } from "zod";

import { POMPE_MAX, SEUIL_POMPE_ALERTE, messageUnionDiscriminee, pompeSchema } from "./commun";

/** Resi — « chute en série 1-2 = un cran vers le bas sans négocier » (PRODUCT.md). */
export const actionRedescentePalierSchema = z.strictObject({
  famille: z.literal("resi"),
  type: z.literal("redescente_palier"),
  variable: z.literal("palier").default("palier"),
  serie_chute: z
    .number()
    .int("la série est un entier")
    .min(1, "la règle ne vise que les séries 1-2")
    .max(2, "la règle ne vise que les séries 1-2"),
  crans: z.literal(1).default(1), // « un cran », sans négocier
});

/** Resi — « pompe ≥ 8/10 = repos allongé » (GLOSSARY, PRODUCT.md). */
export const actionReposAllongeSchema = z.strictObject({
  famille: z.literal("resi"),
  type: z.literal("repos_allonge"),
  variable: z.literal("repos").default("repos"),
  pompe: pompeSchema.min(
    SEUIL_POMPE_ALERTE,
    `repos allongé : la pompe doit atteindre le seuil d'alerte (${SEUIL_POMPE_ALERTE}/10)`
  ).max(POMPE_MAX, "la pompe se note de 0 à 10"),
});

/** Aérobie — « si la pompe dépasse la cible, niveau en dessous » (PRODUCT.md). */
export const actionNiveauEnDessousSchema = z
  .strictObject({
    famille: z.literal("aerobie"),
    type: z.literal("niveau_en_dessous"),
    variable: z.literal("niveau").default("niveau"),
    pompe_relevee: pompeSchema,
    pompe_cible_max: pompeSchema.default(4), // cible 2-4/10, défaut de littérature (PRODUCT.md)
  })
  .superRefine((action, ctx) => {
    if (action.pompe_relevee <= action.pompe_cible_max) {
      ctx.addIssue({
        code: "custom",
        path: ["pompe_relevee"],
        message: `niveau_en_dessous ne s'applique que si la pompe dépasse la cible (relevée ${action.pompe_relevee}, cible max ${action.pompe_cible_max}).`,
      });
    }
  });

/** Force maximale — « douleur = arrêt, pas ajustement » (PRODUCT.md). */
export const actionArretDouleurSchema = z.strictObject({
  famille: z.literal("force_max"),
  type: z.literal("arret_douleur"),
  variable: z.literal("arret").default("arret"),
  motif: z.literal("douleur_tendineuse").default("douleur_tendineuse"),
});

/** Puissance — « stop quand la qualité baisse, pas quand l'échec s'accumule » (PRODUCT.md). */
export const actionFinSeanceQualiteSchema = z.strictObject({
  famille: z.literal("puissance"),
  type: z.literal("fin_seance_qualite"),
  variable: z.literal("arret").default("arret"),
  motif: z.literal("qualite_degradee").default("qualite_degradee"),
});

/** Union discriminée des actions d'adaptation — le contrat de frontière web↔API (ticket #92). */
export const actionAdaptationSchema = z.discriminatedUnion(
  "type",
  [
    actionRedescentePalierSchema,
    actionReposAllongeSchema,
    actionNiveauEnDessousSchema,
    actionArretDouleurSchema,
    actionFinSeanceQualiteSchema,
  ],
  { error: messageUnionDiscriminee }
);
export type ActionAdaptation = z.infer<typeof actionAdaptationSchema>;

/**
 * Les actions d'adaptation de chaque famille, telles que sa grille les définit (PRODUCT.md).
 * Miroir de `ACTIONS_PAR_FAMILLE` côté Python.
 */
export const ACTIONS_PAR_FAMILLE: Record<string, readonly string[]> = {
  resi: ["redescente_palier", "repos_allonge"],
  force_max: ["arret_douleur"],
  puissance: ["fin_seance_qualite"],
  aerobie: ["niveau_en_dessous"],
};
