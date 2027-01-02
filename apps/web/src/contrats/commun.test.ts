/**
 * Contrats communs des familles physiques — tests (Lot 1a, ticket #92, AC3).
 * Miroir de `packages/py/db/src/db/contrats/commun.py` : mêmes valeurs, mêmes contraintes.
 */

import { describe, expect, test } from "bun:test";

import {
  EFFORT_LABELS_FR,
  FAMILLES_LABELS_FR,
  POMPE_MAX,
  POMPE_MIN,
  RECUPERATION_MIN_HEURES,
  SEUIL_POMPE_ALERTE,
  effortSchema,
  familleSchema,
  pompeSchema,
  provenanceSchema,
} from "./commun";

describe("effortSchema — fatigue générale = 5 niveaux (AC3)", () => {
  test("exactement 5 niveaux, dans l'ordre du produit", () => {
    expect(effortSchema.options).toEqual(["leger", "modere", "dur", "tres_dur", "max"]);
  });

  test.each(["leger", "modere", "dur", "tres_dur", "max"] as const)(
    "accepte le niveau « %s »",
    (niveau) => {
      expect(effortSchema.safeParse(niveau).success).toBe(true);
    }
  );

  test.each(["extreme", "epuise", "", "LEGER", 3, 7, null, undefined])(
    "refuse « %s » : pas de 6e niveau, pas de RPE chiffré, pas de libellé libre",
    (valeur) => {
      expect(effortSchema.safeParse(valeur).success).toBe(false);
    }
  );

  test("chaque niveau a son libellé français pour l'UI", () => {
    expect(Object.keys(EFFORT_LABELS_FR).sort()).toEqual(
      ["leger", "modere", "dur", "tres_dur", "max"].sort()
    );
    expect(EFFORT_LABELS_FR.tres_dur).toBe("très dur");
  });
});

describe("pompeSchema — 0-10 entier (AC3)", () => {
  test("accepte 0 et 10, les bornes du glossaire", () => {
    expect(pompeSchema.parse(0)).toBe(POMPE_MIN);
    expect(pompeSchema.parse(10)).toBe(POMPE_MAX);
  });

  test.each([-1, 11, 7.5, "8", null, undefined])("refuse « %s »", (valeur) => {
    expect(pompeSchema.safeParse(valeur).success).toBe(false);
  });

  test("le refus porte un message clair en français", () => {
    const resultat = pompeSchema.safeParse(11);
    expect(resultat.success).toBe(false);
    if (!resultat.success) {
      expect(resultat.error.issues[0]?.message).toContain("0 à 10");
    }
  });

  test("les constantes du protocole sont celles du glossaire", () => {
    expect(SEUIL_POMPE_ALERTE).toBe(8);
    expect(RECUPERATION_MIN_HEURES).toBe(48);
  });
});

describe("familleSchema — les 4 familles physiques (AC1)", () => {
  test("resi, force max, puissance, aérobie/continuité", () => {
    expect(familleSchema.options).toEqual(["resi", "force_max", "puissance", "aerobie"]);
  });

  test("refuse une famille hors contrat avec un message clair", () => {
    const resultat = familleSchema.safeParse("technique");
    expect(resultat.success).toBe(false);
    if (!resultat.success) {
      expect(resultat.error.issues[0]?.message).toContain("resi");
    }
  });

  test("chaque famille a son libellé français", () => {
    expect(Object.keys(FAMILLES_LABELS_FR).sort()).toEqual(
      ["resi", "force_max", "puissance", "aerobie"].sort()
    );
  });
});

describe("provenanceSchema — littérature, test ou personnel (PRODUCT.md Temps 3)", () => {
  test("accepte les 3 sources, refuse le reste avec un message clair", () => {
    expect(provenanceSchema.options).toEqual(["litterature", "test", "personnel"]);
    expect(provenanceSchema.safeParse("coach").success).toBe(false);
    const resultat = provenanceSchema.safeParse("coach");
    if (!resultat.success) {
      expect(resultat.error.issues[0]?.message).toContain("litterature");
    }
  });
});
