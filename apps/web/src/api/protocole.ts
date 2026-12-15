/**
 * Le protocole personnel versionné côté web (Vague 4, #80 — docs/PRODUCT.md, Temps 3) :
 * `GET /api/v1/protocole` lit la version courante + sa provenance ;
 * `POST /api/v1/protocole` crée une nouvelle version (jamais de mise à jour en place).
 */

import { z } from "zod";

import { env } from "../env";
import { erreurHttp } from "./erreur";

const protocoleSchema = z.object({
  version: z.number(),
  valeurs: z.record(z.string(), z.unknown()),
  provenance: z.record(z.string(), z.unknown()),
  created_at: z.string(),
});

export type Protocole = z.infer<typeof protocoleSchema>;

const apiUrl = `${env.VITE_API_URL.replace(/\/+$/u, "")}/api/v1/protocole`;

export const fetchProtocole = (): Promise<Protocole> =>
  fetch(apiUrl)
    .then(async (res) => {
      if (!res.ok) throw await erreurHttp(res);
      return res.json();
    })
    .then((data) => protocoleSchema.parse(data));

export const enregistrerProtocole = (
  valeurs: Record<string, unknown>,
  provenance: Record<string, unknown>
): Promise<Protocole> =>
  fetch(apiUrl, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ valeurs, provenance }),
  }).then(async (res) => {
    if (!res.ok) throw await erreurHttp(res);
    return protocoleSchema.parse(await res.json());
  });
