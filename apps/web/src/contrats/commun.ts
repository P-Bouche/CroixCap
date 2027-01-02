/**
 * Constantes et types communs aux contrats de famille (Lot 1a, ticket #92).
 *
 * Miroir exact de `packages/py/db/src/db/contrats/commun.py` : mêmes valeurs, mêmes contraintes.
 * Sources de vérité : `docs/PRODUCT.md` (grilles, effort 5 niveaux, jamais de RPE chiffré) et
 * `GLOSSARY.md` (pompe 0-10, seuil 8/10, récup 48 h). Les règles y sont encodées telles quelles.
 */

import { z } from "zod";

/** Les 4 familles physiques qui tournent en blocs (docs/PRODUCT.md, « Dominante »). */
export const familleSchema = z.enum(
  ["resi", "force_max", "puissance", "aerobie"],
  "famille inconnue : attendu resi, force_max, puissance ou aerobie (les 4 familles physiques)"
);
export type Famille = z.infer<typeof familleSchema>;

export const FAMILLES_LABELS_FR: Record<Famille, string> = {
  resi: "Endurance de force (resi)",
  force_max: "Force maximale",
  puissance: "Puissance (alactique)",
  aerobie: "Capacité aérobie (continuité)",
};

/**
 * Mesure unique d'effort ressenti — 5 niveaux, jamais de RPE chiffré visible (PRODUCT.md).
 * C'est la « fatigue générale » du ticket #92 : exactement 5 niveaux, pas de valeur chiffrée.
 */
export const effortSchema = z.enum(
  ["leger", "modere", "dur", "tres_dur", "max"],
  "effort invalide : 5 niveaux (leger, modere, dur, tres_dur, max), jamais de RPE chiffré"
);
export type Effort = z.infer<typeof effortSchema>;

export const EFFORT_LABELS_FR: Record<Effort, string> = {
  leger: "léger",
  modere: "modéré",
  dur: "dur",
  tres_dur: "très dur",
  max: "max",
};

export const POMPE_MIN = 0;
export const POMPE_MAX = 10;
export const SEUIL_POMPE_ALERTE = 8; // pompe >= 8/10 = repos allongé (GLOSSARY)
export const RECUPERATION_MIN_HEURES = 48; // repos obligatoire entre deux séances (GLOSSARY)

/** La pompe, quand la grille de la famille la demande : un entier de 0 à 10, rien d'autre. */
export const pompeSchema = z
  .number("la pompe est un nombre entier de 0 à 10")
  .int("la pompe est un nombre entier de 0 à 10")
  .min(POMPE_MIN, "la pompe se note de 0 à 10")
  .max(POMPE_MAX, "la pompe se note de 0 à 10");

/** Provenance d'une valeur du protocole (PRODUCT.md, Temps 3) : le choix personnel gagne. */
export const provenanceSchema = z.enum(
  ["litterature", "test", "personnel"],
  "provenance invalide : attendu litterature, test ou personnel"
);
export type Provenance = z.infer<typeof provenanceSchema>;

/** Issue Zod d'union discriminée, typée minimalement pour le message d'erreur. */
interface IssueUnionDiscriminee {
  code?: string;
  note?: string;
  discriminator?: string;
  options?: readonly unknown[];
  input?: unknown;
}

/**
 * Message clair (français) quand le discriminateur d'une union ne matche aucune branche : cite
 * la valeur reçue ET les tags attendus — miroir de l'erreur pydantic côté API (AC2). À passer
 * en `params` (`{ error: messageUnionDiscriminee }`) de `z.discriminatedUnion`.
 */
export const messageUnionDiscriminee = (issue: IssueUnionDiscriminee): string | undefined => {
  if (issue.code === "invalid_union" && issue.note === "No matching discriminator") {
    const recu = (issue.input as Record<string, unknown> | null)?.[issue.discriminator ?? ""];
    return `valeur de « ${issue.discriminator ?? "discriminateur"} » non reconnue : « ${String(recu)} » — attendu : ${(issue.options ?? []).map(String).join(", ")}`;
  }
  return undefined;
};
