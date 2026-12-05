/**
 * La « séance du jour » côté web : schémas + appels à l'API v1 (`POST /api/v1/seance/...`).
 * Le workflow `propose_session` tourne côté API ; ici on récupère le badge d'état du cycle
 * et les 2-3 options proposées, et on envoie le choix de Paul.
 */

import { z } from "zod";

import { env } from "./env";

const optionSchema = z.object({
  titre: z.string(),
  description: z.string(),
  palier: z.string(),
  duree_minutes: z.number(),
  exercices: z.array(z.string()),
  seance_id: z.number(),
});

const seanceDuJourSchema = z.object({
  gym_nom: z.string(),
  palier_actuel: z.string(),
  palier_propose: z.string(),
  recuperation_restante_minutes: z.number(),
  repos_allonge: z.boolean(),
  options: z.array(optionSchema),
});

export type SeanceDuJour = z.infer<typeof seanceDuJourSchema>;
export type OptionSeance = z.infer<typeof optionSchema>;

/** Contexte du chat : une salle non enregistrée (nom + état du jour) est créée à la volée. */
export interface ContexteSalle {
  gym_nom?: string;
  etat_du_jour?: Record<string, unknown>;
}

const apiUrl = (path: string): string =>
  `${env.VITE_API_URL.replace(/\/+$/u, "")}/api/v1/seance${path}`;

const post = async <T>(path: string, body: unknown): Promise<T> => {
  const res = await fetch(apiUrl(path), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

  if (!res.ok) {
    throw new Error(`La requête a échoué (${res.status}).`);
  }

  return (await res.json()) as T;
};

export const fetchSeanceDuJour = (
  contexte: ContexteSalle = {}
): Promise<SeanceDuJour> =>
  post("/du-jour", contexte).then((data) => seanceDuJourSchema.parse(data));

export const choisirSeance = (seanceId: number): Promise<{ seance_id: number }> =>
  post("/choisir", { seance_id: seanceId });

const optionAdaptationSchema = z.object({
  titre: z.string(),
  description: z.string(),
  variable_changee: z.string(),
  exercices: z.array(z.string()),
});

const adaptationSchema = z.object({
  blocage: z.string(),
  options: z.array(optionAdaptationSchema),
});

export type OptionAdaptation = z.infer<typeof optionAdaptationSchema>;
export type Adaptation = z.infer<typeof adaptationSchema>;

/** Les chips « Quelque chose bloque » du jour, contextuels à l'équipement de la salle. */
export const fetchBlocages = (gymNom: string): Promise<{ blocages: string[] }> =>
  post("/blocages", { gym_nom: gymNom }).then(
    (data) => z.object({ blocages: z.array(z.string()) }).parse(data)
  );

/** Déclare le blocage (texte libre du chat ou chip 2 taps) → 2-3 adaptations. */
export const adapterSeance = (seanceId: number, blocage: string): Promise<Adaptation> =>
  post("/adapter", { seance_id: seanceId, blocage }).then((data) => adaptationSchema.parse(data));

/** Enregistre l'adaptation choisie dans la séance. */
export const choisirAdaptation = (
  seanceId: number,
  adaptation: string
): Promise<{ adaptation_choisie: string }> =>
  post("/adaptation", { seance_id: seanceId, adaptation });
