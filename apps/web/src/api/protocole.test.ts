/**
 * Client `api/protocole` — le champ JSON `valeurs` ne passe que par le schéma validé (AC4),
 * côté lecture (réponse parsée) comme côté écriture (payload validé AVANT l'envoi).
 */

import { afterEach, describe, expect, mock, test } from "bun:test";

import { enregistrerProtocole, fetchProtocole } from "./protocole";
import type { ValeursProtocole } from "../contrats/regles";
import type { Provenance } from "../contrats/commun";

const vraiFetch = globalThis.fetch;

afterEach(() => {
  globalThis.fetch = vraiFetch;
});

const reponseJson = (body: unknown, status = 200): Response =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });

describe("enregistrerProtocole — écriture validée par le schéma (AC4)", () => {
  test("un payload hors contrat est refusé AVANT tout appel réseau", async () => {
    const espion = mock(async () => reponseJson({}));
    globalThis.fetch = espion as unknown as typeof fetch;

    await expect(
      enregistrerProtocole(
        { rpe_cible: 7 } as unknown as ValeursProtocole,
        { rpe_cible: "test" } as Record<string, Provenance>
      )
    ).rejects.toThrow(/rpe_cible/);
    expect(espion).not.toHaveBeenCalled();
  });

  test("une valeur sans provenance est refusée AVANT tout appel réseau", async () => {
    const espion = mock(async () => reponseJson({}));
    globalThis.fetch = espion as unknown as typeof fetch;

    await expect(
      enregistrerProtocole({ palier_depart: "1" }, {})
    ).rejects.toThrow("Provenance manquante");
    expect(espion).not.toHaveBeenCalled();
  });

  test("un couple valide est envoyé normalisé, et la réponse est parsée par le schéma", async () => {
    const espion = mock(async (_url: unknown, init?: RequestInit) => {
      const corps = JSON.parse(String(init?.body));
      expect(corps).toEqual({
        valeurs: { palier_depart: "1", dominante: "resi" },
        provenance: { palier_depart: "test", dominante: "personnel" },
      });
      return reponseJson({
        version: 1,
        valeurs: { palier_depart: "1", dominante: "resi" },
        provenance: { palier_depart: "test", dominante: "personnel" },
        created_at: "2027-01-02T10:00:00+00:00",
      });
    });
    globalThis.fetch = espion as unknown as typeof fetch;

    const protocole = await enregistrerProtocole(
      { palier_depart: "1", dominante: "resi" },
      { palier_depart: "test", dominante: "personnel" }
    );
    expect(protocole.version).toBe(1);
    expect(protocole.valeurs.dominante).toBe("resi");
    expect(espion).toHaveBeenCalledTimes(1);
  });
});

describe("fetchProtocole — lecture parsée par le schéma (AC4)", () => {
  test("une réponse conforme est acceptée", async () => {
    globalThis.fetch = mock(async () =>
      reponseJson({
        version: 2,
        valeurs: { palier_depart: "1" },
        provenance: { palier_depart: "personnel" },
        created_at: "2027-01-02T10:00:00+00:00",
      })
    ) as unknown as typeof fetch;

    const protocole = await fetchProtocole();
    expect(protocole.version).toBe(2);
    expect(protocole.valeurs.palier_depart).toBe("1");
  });

  test("une réponse hors contrat (clé inconnue) est rejetée, pas réinterprétée", async () => {
    globalThis.fetch = mock(async () =>
      reponseJson({
        version: 1,
        valeurs: { rpe_cible: 7 },
        provenance: {},
        created_at: "2027-01-02T10:00:00+00:00",
      })
    ) as unknown as typeof fetch;

    await expect(fetchProtocole()).rejects.toThrow(/rpe_cible/);
  });
});
