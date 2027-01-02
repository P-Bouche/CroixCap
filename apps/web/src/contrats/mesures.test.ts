/**
 * Mesures de chaque famille — union discriminée Zod, tests (Lot 1a, ticket #92, AC1/AC2/AC3).
 * Miroir de `packages/py/db/src/db/contrats/mesures.py` : même discriminateur « famille »,
 * mêmes champs, mêmes contraintes. La pompe n'existe que dans les grilles qui la demandent.
 */

import { describe, expect, test } from "bun:test";

import { mesuresFamilleSchema } from "./mesures";

const messages = (resultat: { success: false; error: { issues: { message: string; path: PropertyKey[] }[] } }) =>
  resultat.error.issues.map((i) => `${i.path.join(".")}: ${i.message}`).join(" | ");

const resiValide = {
  famille: "resi",
  chutes_par_serie: [0, 1, 0, 0],
  pompe_par_serie: [3, 5, 8, 6],
  repos_reels_minutes: 3,
  effort_par_serie: ["modere", "dur", "dur", "tres_dur"],
};

describe("mesures resi — grille de référence (AC1)", () => {
  test("un payload valide passe et garde sa famille", () => {
    const mesures = mesuresFamilleSchema.parse(resiValide);
    expect(mesures.famille).toBe("resi");
    if (mesures.famille === "resi") {
      expect(mesures.pompe_par_serie).toEqual([3, 5, 8, 6]);
    }
  });

  test("la pompe est requise : la grille resi la demande (AC3)", () => {
    const { pompe_par_serie: _omise, ...sansPompe } = resiValide;
    const resultat = mesuresFamilleSchema.safeParse(sansPompe);
    expect(resultat.success).toBe(false);
    if (!resultat.success) expect(messages(resultat)).toContain("pompe_par_serie");
  });

  test.each([-1, 11])("une pompe à %s est refusée avec le champ en erreur (AC2/AC3)", (pompe) => {
    const resultat = mesuresFamilleSchema.safeParse({
      ...resiValide,
      pompe_par_serie: [3, pompe, 8, 6],
    });
    expect(resultat.success).toBe(false);
    if (!resultat.success) {
      expect(messages(resultat)).toContain("pompe_par_serie");
      expect(messages(resultat)).toContain("0 à 10");
    }
  });

  test("des longueurs incohérentes entre séries sont refusées (AC2)", () => {
    const resultat = mesuresFamilleSchema.safeParse({
      ...resiValide,
      effort_par_serie: ["dur", "dur"],
    });
    expect(resultat.success).toBe(false);
    if (!resultat.success) expect(messages(resultat)).toContain("même longueur");
  });

  test("un effort hors des 5 niveaux est refusé, y compris chiffré (AC3)", () => {
    const resultat = mesuresFamilleSchema.safeParse({
      ...resiValide,
      effort_par_serie: ["modere", "dur", "dur", 9],
    });
    expect(resultat.success).toBe(false);
    if (!resultat.success) expect(messages(resultat)).toContain("effort_par_serie");
  });

  test("chutes négatives et champs inconnus sont refusés (AC2)", () => {
    expect(
      mesuresFamilleSchema.safeParse({ ...resiValide, chutes_par_serie: [0, -1, 0, 0] }).success
    ).toBe(false);
    const avecRpe = mesuresFamilleSchema.safeParse({ ...resiValide, rpe: 7 });
    expect(avecRpe.success).toBe(false);
    if (!avecRpe.success) expect(messages(avecRpe)).toContain("rpe");
  });
});

describe("mesures force max (AC1/AC3)", () => {
  test("charge ajoutée ou % du poids de corps, durée par essai, effort à froid", () => {
    const kg = mesuresFamilleSchema.parse({
      famille: "force_max",
      charge_ajoutee_kg: 5.0,
      duree_suspension_secondes: [7, 5, 3],
      effort_par_serie: ["dur", "dur", "tres_dur"],
    });
    expect(kg.famille).toBe("force_max");

    const pct = mesuresFamilleSchema.parse({
      famille: "force_max",
      charge_pct_poids_corps: 110,
      duree_suspension_secondes: [7],
      effort_par_serie: ["dur"],
    });
    expect(pct.famille).toBe("force_max");
  });

  test("sans aucune charge, le payload est refusé avec un message clair (AC2)", () => {
    const resultat = mesuresFamilleSchema.safeParse({
      famille: "force_max",
      duree_suspension_secondes: [7],
      effort_par_serie: ["dur"],
    });
    expect(resultat.success).toBe(false);
    if (!resultat.success) expect(messages(resultat)).toContain("charge");
  });

  test("la pompe fournie à force max est refusée : la grille ne la demande pas (AC3)", () => {
    const resultat = mesuresFamilleSchema.safeParse({
      famille: "force_max",
      charge_ajoutee_kg: 5.0,
      duree_suspension_secondes: [7],
      effort_par_serie: ["dur"],
      pompe_par_serie: [5],
    });
    expect(resultat.success).toBe(false);
    if (!resultat.success) expect(messages(resultat)).toContain("pompe_par_serie");
  });

  test("une durée de suspension nulle est refusée", () => {
    expect(
      mesuresFamilleSchema.safeParse({
        famille: "force_max",
        charge_ajoutee_kg: 5.0,
        duree_suspension_secondes: [0],
        effort_par_serie: ["dur"],
      }).success
    ).toBe(false);
  });
});

describe("mesures puissance (AC1/AC3)", () => {
  test("réussite/échec par répétition, qualité de contact, effort saisi à froid", () => {
    const mesures = mesuresFamilleSchema.parse({
      famille: "puissance",
      repetitions: [{ reussite: true, qualite_contact: "contact net" }, { reussite: false }],
      effort: "dur",
    });
    expect(mesures.famille).toBe("puissance");
  });

  test("la pompe fournie à puissance est refusée (AC3)", () => {
    const resultat = mesuresFamilleSchema.safeParse({
      famille: "puissance",
      repetitions: [{ reussite: true }],
      effort: "dur",
      pompe: 4,
    });
    expect(resultat.success).toBe(false);
    if (!resultat.success) expect(messages(resultat)).toContain("pompe");
  });

  test("un volume vide est refusé", () => {
    expect(
      mesuresFamilleSchema.safeParse({ famille: "puissance", repetitions: [], effort: "dur" })
        .success
    ).toBe(false);
  });
});

describe("mesures aérobie/continuité (AC1/AC3)", () => {
  test("durée continue, pompe relevée début/milieu/fin, récupérations", () => {
    const mesures = mesuresFamilleSchema.parse({
      famille: "aerobie",
      duree_grimpe_continue_minutes: 25,
      pompe_relevee: [2, 3, 4],
      recuperations_minutes: [2, 3],
    });
    expect(mesures.famille).toBe("aerobie");
  });

  test("plus de trois relevés de pompe sont refusés (AC2)", () => {
    const resultat = mesuresFamilleSchema.safeParse({
      famille: "aerobie",
      duree_grimpe_continue_minutes: 25,
      pompe_relevee: [2, 3, 4, 5],
    });
    expect(resultat.success).toBe(false);
    if (!resultat.success) expect(messages(resultat)).toContain("pompe_relevee");
  });

  test("pompe hors 0-10 et durée nulle sont refusées", () => {
    expect(
      mesuresFamilleSchema.safeParse({
        famille: "aerobie",
        duree_grimpe_continue_minutes: 25,
        pompe_relevee: [2, 11],
      }).success
    ).toBe(false);
    expect(
      mesuresFamilleSchema.safeParse({
        famille: "aerobie",
        duree_grimpe_continue_minutes: 0,
        pompe_relevee: [2],
      }).success
    ).toBe(false);
  });
});

describe("l'union discriminée (AC1/AC2)", () => {
  test("une famille inconnue est refusée en listant les tags attendus", () => {
    const resultat = mesuresFamilleSchema.safeParse({ famille: "technique" });
    expect(resultat.success).toBe(false);
    if (!resultat.success) {
      expect(messages(resultat)).toContain("technique");
      expect(messages(resultat)).toContain("resi");
    }
  });

  test("un payload sans famille est refusé", () => {
    expect(mesuresFamilleSchema.safeParse({ chutes_par_serie: [0] }).success).toBe(false);
  });

  test("les 4 familles sont couvertes, chacune par son contrat", () => {
    const payloads: [string, unknown][] = [
      ["resi", resiValide],
      [
        "force_max",
        {
          famille: "force_max",
          charge_ajoutee_kg: 2.5,
          duree_suspension_secondes: [7],
          effort_par_serie: ["dur"],
        },
      ],
      ["puissance", { famille: "puissance", repetitions: [{ reussite: true }], effort: "modere" }],
      ["aerobie", { famille: "aerobie", duree_grimpe_continue_minutes: 20, pompe_relevee: [3] }],
    ];
    for (const [famille, payload] of payloads) {
      expect(mesuresFamilleSchema.parse(payload).famille as string).toBe(famille);
    }
  });
});
