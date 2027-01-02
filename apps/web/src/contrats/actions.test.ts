/**
 * Actions d'adaptation de chaque famille — union discriminée Zod, tests (Lot 1a, ticket #92).
 * Miroir de `packages/py/db/src/db/contrats/actions.py` : mêmes types, mêmes contraintes.
 * Chaque action déclare LA seule variable qu'elle change (« une seule variable à la fois »).
 */

import { describe, expect, test } from "bun:test";

import { ACTIONS_PAR_FAMILLE, actionAdaptationSchema } from "./actions";

const messages = (resultat: { success: false; error: { issues: { message: string; path: PropertyKey[] }[] } }) =>
  resultat.error.issues.map((i) => `${i.path.join(".")}: ${i.message}`).join(" | ");

describe("ACTIONS_PAR_FAMILLE (AC1)", () => {
  test("chaque famille a au moins une action d'adaptation, celle de sa grille", () => {
    expect(Object.keys(ACTIONS_PAR_FAMILLE).sort()).toEqual(
      ["resi", "force_max", "puissance", "aerobie"].sort()
    );
    for (const types of Object.values(ACTIONS_PAR_FAMILLE)) {
      expect(types.length).toBeGreaterThan(0);
    }
  });
});

describe("actions resi (AC1/AC2/AC3)", () => {
  test("redescente_palier encode la règle telle quelle : série 1-2, un cran, variable « palier »", () => {
    const action = actionAdaptationSchema.parse({
      famille: "resi",
      type: "redescente_palier",
      serie_chute: 2,
    });
    expect(action.famille).toBe("resi");
    if (action.type === "redescente_palier") {
      expect(action.variable).toBe("palier");
      expect(action.crans).toBe(1);
    }
  });

  test.each([0, 3, 4])("une chute en série %s n'ouvre pas droit à la redescente (AC2)", (serie) => {
    const resultat = actionAdaptationSchema.safeParse({
      famille: "resi",
      type: "redescente_palier",
      serie_chute: serie,
    });
    expect(resultat.success).toBe(false);
    if (!resultat.success) expect(messages(resultat)).toContain("serie_chute");
  });

  test.each([8, 9, 10])("repos_allonge dès que la pompe atteint %s/10 (AC3)", (pompe) => {
    const action = actionAdaptationSchema.parse({ famille: "resi", type: "repos_allonge", pompe });
    if (action.type === "repos_allonge") {
      expect(action.variable).toBe("repos");
      expect(action.pompe).toBe(pompe);
    }
  });

  test("repos_allonge sous le seuil de 8/10 est refusé (AC2)", () => {
    const resultat = actionAdaptationSchema.safeParse({
      famille: "resi",
      type: "repos_allonge",
      pompe: 7,
    });
    expect(resultat.success).toBe(false);
    if (!resultat.success) expect(messages(resultat)).toContain("pompe");
  });
});

describe("actions aérobie (AC1/AC2)", () => {
  test("niveau_en_dessous quand la pompe dépasse la cible", () => {
    const action = actionAdaptationSchema.parse({
      famille: "aerobie",
      type: "niveau_en_dessous",
      pompe_relevee: 5,
      pompe_cible_max: 4,
    });
    if (action.type === "niveau_en_dessous") {
      expect(action.variable).toBe("niveau");
    }
  });

  test.each([3, 4])("pas de descente de niveau si la pompe (%s) ne dépasse pas la cible", (pompe) => {
    const resultat = actionAdaptationSchema.safeParse({
      famille: "aerobie",
      type: "niveau_en_dessous",
      pompe_relevee: pompe,
    });
    expect(resultat.success).toBe(false);
    if (!resultat.success) expect(messages(resultat)).toContain("cible");
  });
});

describe("actions force max et puissance (AC1)", () => {
  test("arret_douleur : « douleur = arrêt, pas ajustement »", () => {
    const action = actionAdaptationSchema.parse({
      famille: "force_max",
      type: "arret_douleur",
      motif: "douleur_tendineuse",
    });
    if (action.type === "arret_douleur") {
      expect(action.variable).toBe("arret");
    }
  });

  test("fin_seance_qualite : « stop quand la qualité baisse »", () => {
    const action = actionAdaptationSchema.parse({
      famille: "puissance",
      type: "fin_seance_qualite",
      motif: "qualite_degradee",
    });
    if (action.type === "fin_seance_qualite") {
      expect(action.variable).toBe("arret");
    }
  });
});

describe("l'union des actions (AC2)", () => {
  test("un type inconnu est refusé", () => {
    expect(
      actionAdaptationSchema.safeParse({ famille: "resi", type: "action_inconnue" }).success
    ).toBe(false);
  });

  test("une famille incohérente avec le type est refusée", () => {
    // « niveau_en_dessous » est une action de la famille aérobie, pas resi.
    expect(
      actionAdaptationSchema.safeParse({
        famille: "resi",
        type: "niveau_en_dessous",
        pompe_relevee: 9,
      }).success
    ).toBe(false);
  });

  test("une action ne change qu'une seule variable : tout champ en plus est refusé", () => {
    const payloads: unknown[] = [
      { famille: "resi", type: "redescente_palier", serie_chute: 1 },
      { famille: "resi", type: "repos_allonge", pompe: 8 },
      { famille: "aerobie", type: "niveau_en_dessous", pompe_relevee: 6 },
      { famille: "force_max", type: "arret_douleur", motif: "douleur_tendineuse" },
      { famille: "puissance", type: "fin_seance_qualite", motif: "qualite_degradee" },
    ];
    for (const payload of payloads) {
      const action = actionAdaptationSchema.parse(payload);
      expect(action.variable).toBeTruthy();
      expect(
        actionAdaptationSchema.safeParse({ ...(payload as object), autre_variable: "volume" })
          .success
      ).toBe(false);
    }
  });
});
