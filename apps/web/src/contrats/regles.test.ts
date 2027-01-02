/**
 * Champs JSON derrière schémas validés — tests Zod (Lot 1a, ticket #92, AC4).
 * Miroir de `packages/py/db/src/db/contrats/regles.py` et `protocole.py` :
 * `CycleModule.regles_progression` et `Protocole.valeurs` ne sont lus/écrits qu'au travers de
 * ces schémas — jamais réinterprétés différemment par chaque écran.
 */

import { describe, expect, test } from "bun:test";

import {
  reglesProgressionSchema,
  validerVersionProtocole,
  valeursProtocoleSchema,
} from "./regles";

const messages = (resultat: { success: false; error: { issues: { message: string; path: PropertyKey[] }[] } }) =>
  resultat.error.issues.map((i) => `${i.path.join(".")}: ${i.message}`).join(" | ");

/** La forme exacte que le seed Python écrit (REGLES_RESI), plus le discriminateur de famille. */
const reglesResiSeed = {
  famille: "resi",
  protocole: "4x4",
  paliers: "1 à complet",
  calibrage: "bleus, jamais les rouges",
  progression: "palier +1 si la séance est sans chute",
  chute: "chute en série 1-2 → redescente immédiate du palier",
  recuperation: "48 h minimum entre deux séances",
  pompe: "notée 0-10, seuil d'alerte à 8/10 (repos allongé)",
  adaptation: "une seule variable à la fois",
};

describe("regles_progression — schéma validé par famille (AC4)", () => {
  test("les règles resi du seed passent le contrat, telles quelles", () => {
    const regles = reglesProgressionSchema.parse(reglesResiSeed);
    expect(regles.famille).toBe("resi");
    if (regles.famille === "resi") {
      expect(regles.protocole).toBe("4x4");
      expect(regles.calibrage).toBe("bleus, jamais les rouges");
      expect(regles.recuperation).toBe("48 h minimum entre deux séances");
    }
  });

  test("sans famille, le JSON n'est pas interpretable : refusé", () => {
    const { famille: _omise, ...sansFamille } = reglesResiSeed;
    expect(reglesProgressionSchema.safeParse(sansFamille).success).toBe(false);
  });

  test("une règle qui dévie du protocole est refusée avec le champ en erreur (AC2)", () => {
    const rouges = reglesProgressionSchema.safeParse({
      ...reglesResiSeed,
      calibrage: "rouges, tant pis",
    });
    expect(rouges.success).toBe(false);
    if (!rouges.success) expect(messages(rouges)).toContain("calibrage");

    const recup24 = reglesProgressionSchema.safeParse({
      ...reglesResiSeed,
      recuperation: "24 h suffisent",
    });
    expect(recup24.success).toBe(false);
    if (!recup24.success) expect(messages(recup24)).toContain("recuperation");
  });

  test("une clé hors contrat est refusée", () => {
    const resultat = reglesProgressionSchema.safeParse({ ...reglesResiSeed, rpe: "7 sur 10" });
    expect(resultat.success).toBe(false);
    if (!resultat.success) expect(messages(resultat)).toContain("rpe");
  });

  test("les règles des 3 autres familles sont valides, reprises de la table des grilles", () => {
    const forceMax = reglesProgressionSchema.parse({
      famille: "force_max",
      fraicheur: "Toujours frais",
      progression: "progression conservatrice",
      douleur: "douleur = arrêt, pas ajustement",
    });
    expect(forceMax.famille).toBe("force_max");

    const puissance = reglesProgressionSchema.parse({
      famille: "puissance",
      stop: "Stop quand la qualité baisse, pas quand l'échec s'accumule",
      fatigue: "jamais sous fatigue",
    });
    expect(puissance.famille).toBe("puissance");

    const aerobie = reglesProgressionSchema.parse({
      famille: "aerobie",
      regle_pompe: "Si la pompe dépasse la cible, niveau en dessous",
      regle_duree: "calibrer pour tenir la durée cible",
    });
    expect(aerobie.famille).toBe("aerobie");
    if (aerobie.famille === "aerobie") {
      // Cible 2-4/10 : défaut de littérature (PRODUCT.md).
      expect(aerobie.pompe_cible_min).toBe(2);
      expect(aerobie.pompe_cible_max).toBe(4);
    }
  });

  test("les règles d'une famille sont refusées dans le payload d'une autre", () => {
    expect(
      reglesProgressionSchema.safeParse({
        famille: "force_max",
        fraicheur: "Toujours frais",
        progression: "progression conservatrice",
        douleur: "douleur = arrêt, pas ajustement",
        chute: "chute en série 1-2 → redescente immédiate du palier",
      }).success
    ).toBe(false);
  });

  test("une cible de pompe aérobie incohérente ou hors 0-10 est refusée (AC2)", () => {
    const incoherente = reglesProgressionSchema.safeParse({
      famille: "aerobie",
      pompe_cible_min: 5,
      pompe_cible_max: 2,
      regle_pompe: "Si la pompe dépasse la cible, niveau en dessous",
      regle_duree: "calibrer pour tenir la durée cible",
    });
    expect(incoherente.success).toBe(false);
    if (!incoherente.success) expect(messages(incoherente)).toContain("cible");

    expect(
      reglesProgressionSchema.safeParse({
        famille: "aerobie",
        pompe_cible_max: 12,
        regle_pompe: "Si la pompe dépasse la cible, niveau en dessous",
        regle_duree: "calibrer pour tenir la durée cible",
      }).success
    ).toBe(false);
  });
});

describe("Protocole.valeurs — schéma validé (AC4)", () => {
  test("les clés du produit sont acceptées (niveau de départ, objectif daté, dominante…)", () => {
    const valeurs = valeursProtocoleSchema.parse({
      palier_depart: "1",
      objectif: "Passer 7a+ en bloc",
      objectif_date: "2027-03-01",
      dominante: "resi",
      seances_par_semaine: 2,
      recuperation_heures_min: 48,
      calibrage: "bleus",
    });
    expect(valeurs.dominante).toBe("resi");
    expect(valeurs.objectif_date).toBe("2027-03-01");
  });

  test("une clé inconnue est refusée : plus de JSON libre (AC4)", () => {
    const resultat = valeursProtocoleSchema.safeParse({ palier_depart: "1", rpe_cible: 7 });
    expect(resultat.success).toBe(false);
    if (!resultat.success) expect(messages(resultat)).toContain("rpe_cible");
  });

  test.each([
    ["seances_par_semaine", 0],
    ["seances_par_semaine", 4],
    ["recuperation_heures_min", 24],
    ["dominante", "technique"],
    ["calibrage", "rouges"],
    ["objectif_date", "pas-une-date"],
  ])("la valeur hors règles « %s = %s » est refusée (AC2/AC3)", (cle, valeur) => {
    const resultat = valeursProtocoleSchema.safeParse({ [cle]: valeur });
    expect(resultat.success).toBe(false);
    if (!resultat.success) expect(messages(resultat)).toContain(cle);
  });

  test("les grilles personnalisées sont validées par famille, pas du JSON libre", () => {
    const valeurs = valeursProtocoleSchema.parse({
      palier_depart: "1",
      grilles: [
        reglesResiSeed,
        {
          famille: "aerobie",
          regle_pompe: "Si la pompe dépasse la cible, niveau en dessous",
          regle_duree: "calibrer pour tenir la durée cible",
        },
      ],
    });
    expect(valeurs.grilles?.length).toBe(2);

    expect(
      valeursProtocoleSchema.safeParse({ grilles: [{ famille: "resi", protocole: "5x5" }] })
        .success
    ).toBe(false);
  });
});

describe("validerVersionProtocole — chaque valeur porte sa provenance (AC4)", () => {
  test("un couple valide est normalisé par les schémas", () => {
    const version = validerVersionProtocole(
      { palier_depart: "1", objectif: "7a+" },
      { palier_depart: "test", objectif: "personnel" }
    );
    expect(version.valeurs.palier_depart).toBe("1");
    expect(version.provenance).toEqual({ palier_depart: "test", objectif: "personnel" });
  });

  test("une valeur sans provenance est refusée avec un message clair", () => {
    expect(() =>
      validerVersionProtocole({ palier_depart: "1", objectif: "7a+" }, { palier_depart: "test" })
    ).toThrow("Provenance manquante");
  });

  test("une provenance orpheline est refusée avec un message clair", () => {
    expect(() =>
      validerVersionProtocole(
        { palier_depart: "1" },
        { palier_depart: "test", xyz: "test" }
      )
    ).toThrow("Provenance sans valeur");
  });

  test("une provenance hors énumération est refusée avec un message clair", () => {
    expect(() =>
      validerVersionProtocole({ palier_depart: "1" }, { palier_depart: "coach" })
    ).toThrow("Provenance invalide");
  });

  test("des valeurs hors contrat sont refusées avec le champ en erreur", () => {
    expect(() =>
      validerVersionProtocole({ rpe_cible: 7 }, { rpe_cible: "test" })
    ).toThrow(/rpe_cible/);
  });
});
