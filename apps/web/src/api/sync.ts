import { env } from "../env";

/** Same-origin par défaut, comme le client généré : les chemins commencent par `/api`. */
const baseUrl = env.VITE_API_URL.replace(/\/+$/u, "");
const SYNC_URL = `${baseUrl}/api/v1/sync`;

export interface RapportImport {
  importes: number;
  ignores: number;
}

const erreur = async (res: Response, defaut: string): Promise<Error> => {
  try {
    const body = (await res.json()) as { detail?: string };
    if (typeof body.detail === "string") return new Error(body.detail || defaut);
  } catch {
    // Body illisible : le message par défaut parle.
  }
  return new Error(defaut);
};

/** Import initial depuis Oblyk (idempotent, clé voie+date) : le bilan importées/ignorées. */
export const importerOblyk = async (): Promise<RapportImport> => {
  const res = await fetch(`${SYNC_URL}/oblyk/import`, { method: "POST" });
  if (!res.ok) throw await erreur(res, "L’import Oblyk a échoué.");
  return (await res.json()) as RapportImport;
};

/** Export manuel du carnet en CSV (style RP/FL), à importer sur 8a.nu. */
export const exporter8anu = async (): Promise<string> => {
  const res = await fetch(`${SYNC_URL}/8anu/export`);
  if (!res.ok) throw await erreur(res, "L’export 8a.nu a échoué.");
  return res.text();
};
