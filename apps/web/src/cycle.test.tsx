import { describe, expect, spyOn, test } from "bun:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { CycleEtProfil } from "./cycle";

const rendre = () =>
  render(
    <QueryClientProvider client={new QueryClient()}>
      <CycleEtProfil />
    </QueryClientProvider>
  );

const RADAR = {
  Physique: { endurance: 3, force_maximale: 3, puissance: 2, recuperation: 3 },
  Technique: {
    prises: 3,
    placement_pieds: 3,
    lecture_voie: 2,
    equilibre: 3,
    mouvement: 3,
  },
  Tactique: { gestion_effort: 3, choix_sequence: 2, repos_entre_voies: 3 },
  Mental: { concentration: 3, gestion_du_stress: 2, motivation: 4 },
};

const OVERVIEW = {
  profil: {
    id: 1,
    nom: "Paul Bouche",
    objectif_principal: "Progresser en résistance (cycle 4x4)",
    objectifs_secondaires: ["Consigner chaque séance (CR < 30 s)"],
    n_max: "7a",
    n_a_vue: "6c+",
    radar: RADAR,
    plus: "Bonne motivation",
    moins: "Gestion de la pompe en fin de cycle",
  },
  cycle: {
    module_actif: "resi",
    description_module: "Cycle de résistance 4x4, calibré sur les bleus",
    palier_actuel: "2",
    palier_propose: "3",
    recuperation_restante_minutes: 1440,
    repos_allonge: true,
  },
  plan_macro: {
    nom: "Cycle resi nov.–déc. 2026",
    date_debut: "2026-11-02",
    date_fin: "2026-12-31",
    jalons: [
      { type: "coach", nom: "Lundi coach", recurrence: "hebdomadaire", jour: "lundi" },
      { type: "sortie", nom: "Sortie falaise", lieu: "Annot" },
    ],
    objectifs: ["Terminer le cycle resi jusqu’au palier complet"],
  },
};

const reponseJson = (body: unknown, statut = 200): Response =>
  new Response(JSON.stringify(body), {
    status: statut,
    headers: { "content-type": "application/json" },
  });

describe("CycleEtProfil", () => {
  test("affiche le module actif, le palier avec son explication, la récup restante et le repos allongé", async () => {
    spyOn(globalThis, "fetch").mockImplementation(
      (async () => reponseJson(OVERVIEW)) as unknown as typeof fetch
    );

    rendre();

    expect(await screen.findByText("resi")).toBeTruthy();
    expect(screen.getByText(/Palier actuel 2/u)).toBeTruthy();
    expect(screen.getByText(/proposé 3/u)).toBeTruthy();
    // Explication du palier, celle du GLOSSARY : ne progresse que sans chute, redescend en cas de chute.
    expect(screen.getByText(/sans chute/u)).toBeTruthy();
    expect(screen.getByText(/chute en série 1-2/u)).toBeTruthy();
    expect(screen.getByText(/24 h 00/u)).toBeTruthy(); // récup restante
    expect(screen.getByText(/repos allongé/iu)).toBeTruthy();
  });

  test("affiche le plan macro, ses jalons et ses objectifs", async () => {
    spyOn(globalThis, "fetch").mockImplementation(
      (async () => reponseJson(OVERVIEW)) as unknown as typeof fetch
    );

    rendre();

    expect(await screen.findByText("Cycle resi nov.–déc. 2026")).toBeTruthy();
    expect(screen.getByText("Lundi coach")).toBeTruthy();
    expect(screen.getByText(/Annot/u)).toBeTruthy();
    expect(
      screen.getByText("Terminer le cycle resi jusqu’au palier complet")
    ).toBeTruthy();
  });

  test("affiche le radar : 4 domaines, 15 axes notés sur 5", async () => {
    spyOn(globalThis, "fetch").mockImplementation(
      (async () => reponseJson(OVERVIEW)) as unknown as typeof fetch
    );

    rendre();

    // Les domaines du radar (h3 de la section « Radar » ; le formulaire les répète en étiquettes).
    expect(await screen.findByText("Physique", { selector: "h3" })).toBeTruthy();
    expect(screen.getByText("Technique", { selector: "h3" })).toBeTruthy();
    expect(screen.getByText("Tactique", { selector: "h3" })).toBeTruthy();
    expect(screen.getByText("Mental", { selector: "h3" })).toBeTruthy();
    expect(screen.getAllByText("endurance").length).toBeGreaterThan(0);
    expect(screen.getAllByText("3/5").length).toBe(10); // 10 axes notés 3 dans le radar de test
    expect(screen.getByText("4/5")).toBeTruthy(); // motivation
  });

  test("enregistre le profil modifié via POST /api/v1/profil", async () => {
    const appels: { url: string; init?: RequestInit }[] = [];
    spyOn(globalThis, "fetch").mockImplementation(
      (async (url: RequestInfo | URL, init?: RequestInit) => {
        appels.push({ url: String(url), init });
        if (init?.method === "POST") {
          return reponseJson({
            ...OVERVIEW,
            profil: { ...OVERVIEW.profil, n_max: "7a+" },
          });
        }
        return reponseJson(OVERVIEW);
      }) as typeof fetch
    );

    rendre();
    await screen.findByText("Cycle resi nov.–déc. 2026");

    fireEvent.change(screen.getByLabelText("N max"), { target: { value: "7a+" } });
    fireEvent.change(screen.getByLabelText("force_maximale"), { target: { value: "4" } });
    fireEvent.click(screen.getByRole("button", { name: "Enregistrer le profil" }));

    await waitFor(() => {
      const post = appels.find((a) => a.init?.method === "POST");
      expect(post?.url).toBe("/api/v1/profil");
      const body = JSON.parse(String(post?.init?.body)) as Record<string, unknown>;
      expect(body.n_max).toBe("7a+");
      expect(body.objectifs_secondaires).toEqual(["Consigner chaque séance (CR < 30 s)"]);
      expect((body.radar as typeof RADAR).Physique.force_maximale).toBe(4);
    });
  });
});

describe("CycleEtProfil — correctif audit #52", () => {
  test("vider une case radar ne remet pas l'axe à 0 (saisie vide ignorée)", async () => {
    const appels: { url: string; init?: RequestInit }[] = [];
    spyOn(globalThis, "fetch").mockImplementation(
      (async (url: RequestInfo | URL, init?: RequestInit) => {
        appels.push({ url: String(url), init });
        return reponseJson(OVERVIEW);
      }) as typeof fetch
    );

    rendre();
    await screen.findByText("Cycle resi nov.–déc. 2026");

    fireEvent.change(screen.getByLabelText("force_maximale"), { target: { value: "" } });
    fireEvent.click(screen.getByRole("button", { name: "Enregistrer le profil" }));

    await waitFor(() => {
      const post = appels.find((a) => a.init?.method === "POST");
      const body = JSON.parse(String(post?.init?.body)) as Record<string, unknown>;
      // La case vidée est ignorée : l'axe garde sa valeur d'origine (3), pas 0.
      expect((body.radar as typeof RADAR).Physique.force_maximale).toBe(3);
    });
  });
});
