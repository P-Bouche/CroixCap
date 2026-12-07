/**
 * Le profil et la vue d'ensemble du cycle côté web (écran « Cycle & plan macro », ticket #36) :
 * `GET /api/v1/profil` lit le Profile + le module actif + le badge du cycle + le plan macro ;
 * `POST /api/v1/profil` met à jour le Profile existant en place (mono-utilisateur v1, ADR 0003).
 */

import { z } from "zod";

import { env } from "../env";

const radarSchema = z.record(
  z.string(),
  z.record(z.string(), z.number().int().min(0).max(5))
);

export const profilSchema = z.object({
  id: z.number(),
  nom: z.string(),
  objectif_principal: z.string(),
  objectifs_secondaires: z.array(z.string()),
  n_max: z.string(),
  n_a_vue: z.string(),
  radar: radarSchema,
  plus: z.string(),
  moins: z.string(),
});

const cycleSchema = z.object({
  module_actif: z.string(),
  description_module: z.string(),
  palier_actuel: z.string(),
  palier_propose: z.string(),
  recuperation_restante_minutes: z.number(),
  repos_allonge: z.boolean(),
});

const planMacroSchema = z.object({
  nom: z.string(),
  date_debut: z.string(),
  date_fin: z.string(),
  jalons: z.array(z.record(z.string(), z.unknown())),
  objectifs: z.array(z.string()),
});

export const profilOverviewSchema = z.object({
  profil: profilSchema,
  cycle: cycleSchema,
  plan_macro: planMacroSchema.nullable(),
});

export type Radar = z.infer<typeof radarSchema>;
export type Profil = z.infer<typeof profilSchema>;
export type Cycle = z.infer<typeof cycleSchema>;
export type PlanMacro = z.infer<typeof planMacroSchema>;
export type ProfilOverview = z.infer<typeof profilOverviewSchema>;

/** Les champs éditables du Profile (écran dédié, ADR 0003) — le radar : 4 domaines, 15 axes 0-5. */
export interface ProfilModifiable {
  objectif_principal: string;
  objectifs_secondaires: string[];
  n_max: string;
  n_a_vue: string;
  radar: Radar;
  plus: string;
  moins: string;
}

const PROFIL_URL = `${env.VITE_API_URL.replace(/\/+$/u, "")}/api/v1/profil`;

const erreur = async (res: Response, defaut: string): Promise<Error> => {
  try {
    const body = (await res.json()) as { detail?: string | { msg?: string }[] };
    if (typeof body.detail === "string") return new Error(body.detail || defaut);
    if (Array.isArray(body.detail)) {
      const messages = body.detail.map((p) => p.msg ?? "").filter(Boolean);
      if (messages.length > 0) return new Error(messages.join(" · "));
    }
  } catch {
    // Body illisible : le message par défaut parle.
  }
  return new Error(defaut);
};

/** Lecture : profil + cycle actif + plan macro (ne crée ni ne modifie rien). */
export const fetchProfil = async (): Promise<ProfilOverview> => {
  const res = await fetch(PROFIL_URL);
  if (!res.ok) throw await erreur(res, "Le profil n’a pas pu être chargé.");
  return profilOverviewSchema.parse(await res.json());
};

/** Édition du Profile existant en place (mono-utilisateur v1 : jamais de création). */
export const enregistrerProfil = async (
  maj: ProfilModifiable
): Promise<ProfilOverview> => {
  const res = await fetch(PROFIL_URL, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(maj),
  });
  if (!res.ok) throw await erreur(res, "Le profil n’a pas pu être enregistré.");
  return profilOverviewSchema.parse(await res.json());
};
