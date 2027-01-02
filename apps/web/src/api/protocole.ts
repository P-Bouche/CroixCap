/**
 * Le protocole personnel versionné côté web (Vague 4, #80 — docs/PRODUCT.md, Temps 3) :
 * `GET /api/v1/protocole` lit la version courante + sa provenance ;
 * `POST /api/v1/protocole` crée une nouvelle version (jamais de mise à jour en place).
 *
 * Lot 1a (ticket #92, AC4) : `valeurs` et `provenance` ne sont plus du JSON libre — ils passent
 * par les schémas validés de `../contrats/regles` (miroir des DTO Pydantic de l'API). La lecture
 * parse la réponse par le schéma ; l'écriture valide le payload AVANT l'envoi (jamais de JSON
 * libre parti sur le réseau, jamais de réponse hors contrat réinterprétée par l'écran).
 */

import { z } from "zod";

import { env } from "../env";
import { provenanceSchema, type Provenance } from "../contrats/commun";
import {
  validerVersionProtocole,
  valeursProtocoleSchema,
  type ValeursProtocole,
} from "../contrats/regles";
import { erreurHttp } from "./erreur";

const protocoleSchema = z.object({
  version: z.number(),
  valeurs: valeursProtocoleSchema,
  provenance: z.record(z.string(), provenanceSchema),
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

export const enregistrerProtocole = async (
  valeurs: ValeursProtocole,
  provenance: Record<string, Provenance>
): Promise<Protocole> => {
  // AC4 : le couple (valeurs, provenance) est validé par le schéma AVANT l'envoi — un payload
  // hors contrat est refusé ici, avec un message clair, sans appel réseau.
  const version = validerVersionProtocole(valeurs, provenance);
  const res = await fetch(apiUrl, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(version),
  });
  if (!res.ok) throw await erreurHttp(res);
  return protocoleSchema.parse(await res.json());
};
