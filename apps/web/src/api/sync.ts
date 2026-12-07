import { env } from "../env";
import { erreurHttp } from "./erreur";

/** Same-origin par défaut, comme le client généré : les chemins commencent par `/api`. */
const baseUrl = env.VITE_API_URL.replace(/\/+$/u, "");
const SYNC_URL = `${baseUrl}/api/v1/sync`;

export interface RapportImport {
  importes: number;
  ignores: number;
}

/** Import initial depuis Oblyk (idempotent, clé voie+date) : le bilan importées/ignorées. */
export const importerOblyk = async (): Promise<RapportImport> => {
  const res = await fetch(`${SYNC_URL}/oblyk/import`, { method: "POST" });
  if (!res.ok) throw await erreurHttp(res, "L’import Oblyk a échoué.");
  return (await res.json()) as RapportImport;
};

/** Export manuel du carnet en CSV (style RP/FL), à importer sur 8a.nu. */
export const exporter8anu = async (): Promise<string> => {
  const res = await fetch(`${SYNC_URL}/8anu/export`);
  if (!res.ok) throw await erreurHttp(res, "L’export 8a.nu a échoué.");
  return res.text();
};
