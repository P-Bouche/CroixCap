/**
 * La « séance du jour » côté web : schémas + appels à l'API v1. Split lecture/écriture (ticket #34) :
 * `GET /api/v1/seance/du-jour` lit l'état + les options déjà proposées sans rien créer ;
 * `POST /api/v1/seance/proposer` régénère les options. Le workflow `propose_session` tourne côté
 * API ; ici on récupère le badge d'état du cycle et les options, et on envoie le choix de Paul.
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
  statut: z.string().default("proposee"),
});

const seanceDuJourSchema = z.object({
  gym_nom: z.string(),
  palier_actuel: z.string(),
  palier_propose: z.string(),
  recuperation_restante_minutes: z.number(),
  repos_allonge: z.boolean(),
  blocages_suggeres: z.array(z.string()),
  options: z.array(optionSchema),
});

export type SeanceDuJour = z.infer<typeof seanceDuJourSchema>;
export type OptionSeance = z.infer<typeof optionSchema>;

const adaptationSchema = z.object({
  titre: z.string(),
  description: z.string(),
  variable: z.string(),
  exercices: z.array(z.string()),
});

const propositionAdaptationSchema = z.object({
  seance_id: z.number(),
  gym_nom: z.string(),
  blocage: z.string(),
  blocages_suggeres: z.array(z.string()),
  adaptations: z.array(adaptationSchema),
});

export type PropositionAdaptation = z.infer<typeof propositionAdaptationSchema>;
export type Adaptation = z.infer<typeof adaptationSchema>;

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
    // Le détail renvoyé par l'API (ex. « Blocage non reconnu ») est affiché tel quel.
    const detail = (await res.json().catch(() => null)) as { detail?: string } | null;
    throw new Error(detail?.detail ?? `La requête a échoué (${res.status}).`);
  }

  return (await res.json()) as T;
};

/** Lecture seule : badge du cycle + options déjà proposées aujourd'hui (ne crée rien). */
export const fetchSeanceDuJour = (): Promise<SeanceDuJour> =>
  fetch(apiUrl("/du-jour"))
    .then((res) => {
      if (!res.ok) throw new Error(`La requête a échoué (${res.status}).`);
      return res.json();
    })
    .then((data) => seanceDuJourSchema.parse(data));

/** Régénère les options de la séance du jour (ménage auto des proposées non choisies). */
export const proposerSeance = (contexte: ContexteSalle = {}): Promise<SeanceDuJour> =>
  post("/proposer", contexte).then((data) => seanceDuJourSchema.parse(data));

export const choisirSeance = (seanceId: number): Promise<{ seance_id: number }> =>
  post("/choisir", { seance_id: seanceId });

/** Déclaration d'un blocage (chip canonique ou texte libre du chat) → 2-3 adaptations proposées. */
export interface Blocage {
  seance_id: number;
  blocage?: string;
  texte_libre?: string;
  niveau_fatigue?: number;
}

export const fetchAdaptations = (
  blocage: Blocage
): Promise<PropositionAdaptation> =>
  post("/adapter", blocage).then((data) => propositionAdaptationSchema.parse(data));

/** Enregistre l'adaptation choisie dans la séance (champs blocage + adaptation choisie). */
export const choisirAdaptation = (
  seanceId: number,
  index: number
): Promise<{ seance_id: number; adaptation_choisie: string; blocages: string[] }> =>
  post("/adaptation/choisir", { seance_id: seanceId, index });
