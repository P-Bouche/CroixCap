import { env } from "../env";
import { erreurHttp } from "./erreur";

/** Same-origin par défaut, comme le client généré : les chemins commencent par `/api`. */
const baseUrl = env.VITE_API_URL.replace(/\/+$/u, "");
const TICKLIST_URL = `${baseUrl}/api/v1/ticklist`;

export type Realisation = "croix" | "flash";

export interface EntreeTicklist {
  id: number;
  voie: string;
  lieu: string;
  date: string;
  realisation: Realisation;
  note: string;
}

export interface SaisieCroix {
  voie: string;
  lieu: string;
  date: string;
  realisation: Realisation;
  note: string;
}

export const listerTicklist = async (): Promise<EntreeTicklist[]> => {
  const res = await fetch(TICKLIST_URL);
  if (!res.ok) throw await erreurHttp(res, "Le carnet de croix n’a pas pu être chargé.");
  return (await res.json()) as EntreeTicklist[];
};

export const saisirCroix = async (saisie: SaisieCroix): Promise<EntreeTicklist> => {
  const res = await fetch(TICKLIST_URL, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(saisie),
  });
  if (!res.ok) throw await erreurHttp(res, "La croix n’a pas pu être enregistrée.");
  return (await res.json()) as EntreeTicklist;
};
