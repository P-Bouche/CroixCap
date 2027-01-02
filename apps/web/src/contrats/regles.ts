/**
 * Champs JSON derrière schémas validés — Zod (Lot 1a, ticket #92, AC4).
 *
 * Miroir exact de `packages/py/db/src/db/contrats/regles.py` et `protocole.py` :
 * - `reglesProgressionSchema` valide `CycleModule.regles_progression` (union par `famille`) ;
 * - `valeursProtocoleSchema` valide `Protocole.valeurs` (clés du Temps 3 de PRODUCT.md) ;
 * - `validerVersionProtocole` valide le couple (valeurs, provenance) : chaque valeur porte sa
 *   provenance, aucune provenance orpheline.
 *
 * Ces champs ne sont lus/écrits qu'au travers de ces schémas — jamais réinterprétés
 * différemment par chaque écran. Une règle qui change se change dans ce contrat, pas dans un
 * JSON à la main.
 */

import { z } from "zod";

import {
  RECUPERATION_MIN_HEURES,
  familleSchema,
  messageUnionDiscriminee,
  pompeSchema,
  provenanceSchema,
  type Provenance,
} from "./commun";

/** Grille resi — les règles du protocole encodées telles quelles (seed REGLES_RESI, GLOSSARY). */
export const reglesResiSchema = z.strictObject({
  famille: z.literal("resi"),
  protocole: z.literal("4x4"),
  paliers: z.literal("1 à complet"),
  calibrage: z.literal("bleus, jamais les rouges"),
  progression: z.literal("palier +1 si la séance est sans chute"),
  chute: z.literal("chute en série 1-2 → redescente immédiate du palier"),
  recuperation: z.literal("48 h minimum entre deux séances"),
  pompe: z.literal("notée 0-10, seuil d'alerte à 8/10 (repos allongé)"),
  adaptation: z.literal("une seule variable à la fois"),
});

/** Force maximale (PRODUCT.md) : toujours frais, progression conservatrice, douleur = arrêt. */
export const reglesForceMaxSchema = z.strictObject({
  famille: z.literal("force_max"),
  fraicheur: z.literal("Toujours frais"),
  progression: z.literal("progression conservatrice"),
  douleur: z.literal("douleur = arrêt, pas ajustement"),
});

/** Puissance alactique (PRODUCT.md) : stop quand la qualité baisse, jamais sous fatigue. */
export const reglesPuissanceSchema = z.strictObject({
  famille: z.literal("puissance"),
  stop: z.literal("Stop quand la qualité baisse, pas quand l'échec s'accumule"),
  fatigue: z.literal("jamais sous fatigue"),
});

/** Capacité aérobie / continuité (PRODUCT.md) : cible 2-4/10, niveau en dessous si dépassée. */
export const reglesAerobieSchema = z
  .strictObject({
    famille: z.literal("aerobie"),
    pompe_cible_min: pompeSchema.default(2),
    pompe_cible_max: pompeSchema.default(4),
    regle_pompe: z.literal("Si la pompe dépasse la cible, niveau en dessous"),
    regle_duree: z.literal("calibrer pour tenir la durée cible"),
  })
  .superRefine((regles, ctx) => {
    if (regles.pompe_cible_min > regles.pompe_cible_max) {
      ctx.addIssue({
        code: "custom",
        path: ["pompe_cible_min"],
        message: "la cible de pompe est incohérente : le min ne peut pas dépasser le max.",
      });
    }
  });

/** Union discriminée des règles de progression par famille. */
export const reglesProgressionSchema = z.discriminatedUnion(
  "famille",
  [reglesResiSchema, reglesForceMaxSchema, reglesPuissanceSchema, reglesAerobieSchema],
  { error: messageUnionDiscriminee }
);
export type ReglesProgression = z.infer<typeof reglesProgressionSchema>;

/** Les valeurs d'une version du protocole personnel, validées (PRODUCT.md, Temps 3). */
export const valeursProtocoleSchema = z.strictObject({
  palier_depart: z.string().nullish(), // niveau de départ du cycle, ex. « 1 »
  objectif: z.string().nullish(),
  objectif_date: z
    .string()
    .regex(/^\d{4}-\d{2}-\d{2}$/u, "date invalide : attendu YYYY-MM-DD")
    .nullish(), // objectif daté : la borne du macrocycle
  dominante: familleSchema.nullish(),
  seances_par_semaine: z
    .number()
    .int("le volume hebdo est un entier")
    .min(1, "volume hebdomadaire flexible : 1 à 3 séances")
    .max(3, "volume hebdomadaire flexible : 1 à 3 séances")
    .nullish(),
  recuperation_heures_min: z
    .number()
    .int("la récup est un entier d'heures")
    .min(RECUPERATION_MIN_HEURES, "contrainte dure : 48 h de récup minimum entre deux séances")
    .nullish(),
  calibrage: z.literal("bleus", "calibrage sur les bleus, jamais les rouges").nullish(),
  grilles: z.array(reglesProgressionSchema).nullish(), // valeurs personnalisées des grilles
});
export type ValeursProtocole = z.infer<typeof valeursProtocoleSchema>;

export const provenanceProtocoleSchema = z.record(z.string(), provenanceSchema);

/**
 * Valide le couple (valeurs, provenance) d'une version de protocole (ticket #92, AC4) :
 * les valeurs passent `valeursProtocoleSchema`, chaque provenance est dans l'énumération, chaque
 * valeur porte sa provenance et aucune provenance n'est orpheline (PRODUCT.md, Temps 3).
 *
 * Lève une `Error` avec un message clair en français ; ne fait aucun appel réseau.
 */
export const validerVersionProtocole = (
  valeurs: unknown,
  provenance: unknown
): { valeurs: ValeursProtocole; provenance: Record<string, Provenance> } => {
  const valeursValidees = valeursProtocoleSchema.parse(valeurs);

  // Provenance : chaque entrée dans l'énumération, avec un message clair nommant la clé.
  const brut = provenance ?? {};
  if (typeof brut !== "object" || Array.isArray(brut)) {
    throw new Error(
      "Provenance invalide : attendu un objet « clé → litterature | test | personnel »."
    );
  }
  const provenanceValidee: Record<string, Provenance> = {};
  for (const [cle, valeur] of Object.entries(brut)) {
    const resultat = provenanceSchema.safeParse(valeur);
    if (!resultat.success) {
      throw new Error(
        `Provenance invalide pour « ${cle} » : « ${String(valeur)} » (attendu : litterature, test ou personnel).`
      );
    }
    provenanceValidee[cle] = resultat.data;
  }

  const clesValeurs = new Set(
    Object.entries(valeursValidees)
      .filter(([, valeur]) => valeur !== undefined && valeur !== null)
      .map(([cle]) => cle)
  );
  const clesProvenance = new Set(Object.keys(provenanceValidee));

  const manquantes = [...clesValeurs].filter((cle) => !clesProvenance.has(cle));
  if (manquantes.length > 0) {
    throw new Error(
      `Provenance manquante pour : ${manquantes.sort().join(", ")}. Chaque valeur du protocole porte sa provenance (litterature, test ou personnel).`
    );
  }
  const orphelines = [...clesProvenance].filter((cle) => !clesValeurs.has(cle));
  if (orphelines.length > 0) {
    throw new Error(`Provenance sans valeur correspondante : ${orphelines.sort().join(", ")}.`);
  }

  return { valeurs: valeursValidees, provenance: provenanceValidee };
};
