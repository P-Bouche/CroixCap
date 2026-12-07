/**
 * Le chatbot ancré sur l'état de l'app côté web (ticket #39, ADR 0002) : `POST /api/v1/chat/message`.
 * Le chat renvoie une réponse + éventuellement une action en attente de confirmation par tap ;
 * l'écriture passe par les endpoints de séance existants (`/seance/choisir`, `/seance/adapter`, …).
 */

import { z } from "zod";

import { erreurHttp } from "./api/erreur";
import { env } from "./env";

const actionEnAttenteSchema = z.object({
  type: z.enum(["choisir", "blocage", "proposer", "croix"]),
  seance_id: z.number().nullable(),
  blocage: z.string().nullable(),
  texte_libre: z.string().nullable(),
  gym_nom: z.string().nullable(),
  voie: z.string().nullable(),
  lieu: z.string().nullable(),
  realisation: z.string().nullable(),
  note: z.string().nullable(),
});

const reponseChatSchema = z.object({
  reponse: z.string(),
  action: actionEnAttenteSchema.nullable(),
});

export type ActionEnAttente = z.infer<typeof actionEnAttenteSchema>;
export type ReponseChat = z.infer<typeof reponseChatSchema>;

/** Envoie un message au chatbot ancré (snapshot + règles côté serveur, v1 stateless). */
export const envoyerMessageChat = (message: string): Promise<ReponseChat> =>
  fetch(`${env.VITE_API_URL.replace(/\/+$/u, "")}/api/v1/chat/message`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message }),
  }).then(async (res) => {
    if (!res.ok) throw await erreurHttp(res);
    return reponseChatSchema.parse(await res.json());
  });
