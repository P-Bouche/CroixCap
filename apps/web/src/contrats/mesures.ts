/**
 * Mesures de chaque famille physique — union discriminée Zod par `famille` (Lot 1a, ticket #92).
 *
 * Miroir exact de `packages/py/db/src/db/contrats/mesures.py` : même discriminateur, mêmes
 * champs, mêmes contraintes. Chaque famille a le contrat de SES mesures, repris tels quels de la
 * table des grilles de `docs/PRODUCT.md`. Les objets sont `strictObject` : la pompe fournie à une
 * famille dont la grille ne la demande pas est REFUSÉE, pas silencieusement ignorée.
 */

import { z } from "zod";

import { effortSchema, messageUnionDiscriminee, pompeSchema } from "./commun";

const entierPositif = (message: string) => z.number().int(message).min(0, message);

/** Endurance de force (resi) — grille de référence : pompe, chutes, repos réels, effort par série. */
export const mesuresResiSchema = z
  .strictObject({
    famille: z.literal("resi"),
    chutes_par_serie: z
      .array(entierPositif("les chutes sont un entier >= 0"))
      .min(1, "au moins une série"),
    pompe_par_serie: z.array(pompeSchema).min(1, "au moins une série"),
    repos_reels_minutes: entierPositif("les repos réels sont un entier >= 0").nullish(),
    effort_par_serie: z.array(effortSchema).min(1, "au moins une série"),
  })
  .superRefine((mesures, ctx) => {
    // Une entrée par série pour chutes/pompe/effort : des longueurs incohérentes ne doivent
    // jamais être réinterprétées par chaque écran.
    const longueurs = new Set([
      mesures.chutes_par_serie.length,
      mesures.pompe_par_serie.length,
      mesures.effort_par_serie.length,
    ]);
    if (longueurs.size !== 1) {
      ctx.addIssue({
        code: "custom",
        path: ["effort_par_serie"],
        message:
          "chutes_par_serie, pompe_par_serie et effort_par_serie doivent avoir la même longueur (une entrée par série).",
      });
    }
  });
export type MesuresResi = z.infer<typeof mesuresResiSchema>;

/** Force maximale : charge ajoutée OU % du poids de corps, durée par essai, effort à froid. */
export const mesuresForceMaxSchema = z
  .strictObject({
    famille: z.literal("force_max"),
    charge_ajoutee_kg: z.number().min(0, "la charge ajoutée est >= 0").nullish(),
    charge_pct_poids_corps: entierPositif("le % du poids de corps est un entier >= 0").nullish(),
    duree_suspension_secondes: z
      .array(z.number().int("la durée est un entier").positive("la durée de suspension est > 0"))
      .min(1, "au moins un essai"),
    effort_par_serie: z.array(effortSchema).min(1, "au moins une série"), // saisi à froid
  })
  .superRefine((mesures, ctx) => {
    if (mesures.charge_ajoutee_kg == null && mesures.charge_pct_poids_corps == null) {
      ctx.addIssue({
        code: "custom",
        path: ["charge_ajoutee_kg"],
        message: "Force maximale : renseigner la charge ajoutée (kg) ou le % du poids de corps.",
      });
    }
  });
export type MesuresForceMax = z.infer<typeof mesuresForceMaxSchema>;

/**
 * Une répétition de puissance alactique. « Qualité de contact » n'a pas d'échelle chiffrée
 * validée dans PRODUCT.md : texte libre (canal des sensations fines), l'agent n'invente pas
 * d'échelle (gouvernance des grilles).
 */
export const repetitionPuissanceSchema = z.strictObject({
  reussite: z.boolean(),
  qualite_contact: z.string().nullish(),
});

/** Puissance alactique : réussite/échec par répétition, volume faible saisi à froid. */
export const mesuresPuissanceSchema = z.strictObject({
  famille: z.literal("puissance"),
  repetitions: z.array(repetitionPuissanceSchema).min(1, "au moins une répétition (volume faible)"),
  effort: effortSchema, // saisi à froid — jamais sous fatigue
});
export type MesuresPuissance = z.infer<typeof mesuresPuissanceSchema>;

/** Capacité aérobie / continuité : durée continue, pompe relevée début/milieu/fin, récupérations. */
export const mesuresAerobieSchema = z.strictObject({
  famille: z.literal("aerobie"),
  duree_grimpe_continue_minutes: z
    .number()
    .int("la durée est un entier")
    .positive("la durée de grimpe continue est > 0"),
  pompe_relevee: z
    .array(pompeSchema)
    .min(1, "au moins un relevé de pompe")
    .max(3, "la pompe est relevée début / milieu / fin : 3 relevés maximum"),
  recuperations_minutes: z
    .array(entierPositif("les récupérations sont un entier >= 0"))
    .default([]),
});
export type MesuresAerobie = z.infer<typeof mesuresAerobieSchema>;

/** Union discriminée des mesures par famille — le contrat de frontière web↔API (ticket #92). */
export const mesuresFamilleSchema = z.discriminatedUnion(
  "famille",
  [mesuresResiSchema, mesuresForceMaxSchema, mesuresPuissanceSchema, mesuresAerobieSchema],
  { error: messageUnionDiscriminee }
);
export type MesuresFamille = z.infer<typeof mesuresFamilleSchema>;
