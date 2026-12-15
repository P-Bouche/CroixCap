import { describe, expect, test } from "bun:test";

import { erreurHttp } from "./erreur";

const reponse = (status: number, body: unknown): Response =>
  new Response(JSON.stringify(body), { status });

describe("erreurHttp", () => {
  test("un détail lisible de l'API est le message de l'erreur", async () => {
    const erreur = await erreurHttp(reponse(400, { detail: "Blocage non reconnu." }));
    expect(erreur.message).toBe("Blocage non reconnu.");
  });

  test("les problèmes de champs d'un 422 sont joints par « · »", async () => {
    const erreur = await erreurHttp(
      reponse(422, {
        detail: [
          { loc: ["body", "voie"], msg: "Field required" },
          { loc: ["body", "date"], msg: "Input should be a valid date" },
        ],
      })
    );
    expect(erreur.message).toBe("Field required · Input should be a valid date");
  });

  test("sans détail lisible, le message par défaut donné parle", async () => {
    const erreur = await erreurHttp(reponse(500, { detail: "" }), "Le profil n’a pas pu être chargé.");
    expect(erreur.message).toBe("Le profil n’a pas pu être chargé.");
  });

  test("sans message par défaut, le statut HTTP parle", async () => {
    const erreur = await erreurHttp(new Response("pas du JSON", { status: 503 }));
    expect(erreur.message).toBe("La requête a échoué (503).");
  });
});
