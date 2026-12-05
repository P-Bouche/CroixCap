import { env } from "../env";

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

export const listerTicklist = async (): Promise<EntreeTicklist[]> => {
  const res = await fetch(TICKLIST_URL);
  if (!res.ok) throw await erreur(res, "Le carnet de croix n’a pas pu être chargé.");
  return (await res.json()) as EntreeTicklist[];
};

export const saisirCroix = async (saisie: SaisieCroix): Promise<EntreeTicklist> => {
  const res = await fetch(TICKLIST_URL, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(saisie),
  });
  if (!res.ok) throw await erreur(res, "La croix n’a pas pu être enregistrée.");
  return (await res.json()) as EntreeTicklist;
};
