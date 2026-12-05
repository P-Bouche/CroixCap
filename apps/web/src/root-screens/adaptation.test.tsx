import { afterEach, beforeEach, describe, expect, mock, test } from "bun:test";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";

import { Home } from "./croixcap";

const PROPOSITION = {
  gym_nom: "BlocParty",
  palier_actuel: "2",
  palier_propose: "3",
  recuperation_restante_minutes: 0,
  repos_allonge: false,
  options: [
    {
      titre: "4x4 — palier 3",
      description: "4 séries de 4 voies calibrées sur les bleus (jamais les rouges), palier 3.",
      palier: "3",
      duree_minutes: 60,
      exercices: ["Échauffement technique", "4x4", "Descente + étirements"],
      seance_id: 1,
    },
  ],
};

const BLOCAGES = ["foule", "section_fermee", "fatigue", "kilter"];

const ADAPTATION = {
  blocage: "kilter",
  options: [
    {
      titre: "Lecture de voie à la place du bloc bloqué — palier 3",
      description:
        "Lecture de voie remplace Bloc limité sur Kilter (même domaine Technique), le reste ne change pas.",
      variable_changee: "bloc technique",
      exercices: ["Échauffement technique", "4x4", "Lecture de voie", "Descente + étirements"],
    },
    {
      titre: "Travail de placement des pieds à la place du bloc bloqué — palier 3",
      description:
        "Travail de placement des pieds remplace Bloc limité sur Kilter (même domaine Technique).",
      variable_changee: "bloc technique",
      exercices: [
        "Échauffement technique",
        "4x4",
        "Travail de placement des pieds",
        "Descente + étirements",
      ],
    },
  ],
};

const reponse = (data: unknown) =>
  new Response(JSON.stringify(data), {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });

interface Appel {
  url: string;
  init?: RequestInit;
}

let appels: Appel[];
const vraiFetch = globalThis.fetch;

/** Route les appels par URL : chaque endpoint de l'API v1 a sa réponse simulée. */
const fetchSimule = (blocages: string[] = BLOCAGES) =>
  mock(async (url: unknown, init?: RequestInit) => {
    appels.push({ url: String(url), init });
    if (String(url).endsWith("/seance/blocages")) {
      return reponse({ blocages });
    }
    if (String(url).endsWith("/seance/adapter")) {
      return reponse(ADAPTATION);
    }
    if (String(url).endsWith("/seance/adaptation")) {
      return reponse({
        seance_id: 1,
        blocages: ["kilter"],
        adaptation_choisie: JSON.parse(String(init?.body)).adaptation,
      });
    }
    return reponse(PROPOSITION);
  }) as unknown as typeof fetch;

const renderHome = () => {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <Home />
    </QueryClientProvider>
  );
};

beforeEach(() => {
  appels = [];
});

afterEach(() => {
  cleanup();
  globalThis.fetch = vraiFetch;
});

describe("adaptation d'un blocage, contextuelle à la salle", () => {
  test("les chips « Quelque chose bloque » viennent de l'équipement de la salle du jour", async () => {
    globalThis.fetch = fetchSimule();
    renderHome();
    fireEvent.click(await screen.findByText("Discuter / choisir"));
    // Raccourci 2 taps : tap 1 « Quelque chose bloque », tap 2 le chip.
    fireEvent.click(await screen.findByText("Quelque chose bloque"));

    // Les chips sont demandées pour la salle du jour (BlocParty, équipée d'un Kilter).
    await waitFor(() => {
      const appel = appels.find((a) => a.url.endsWith("/api/v1/seance/blocages"));
      expect(appel).toBeTruthy();
      expect(JSON.parse(String(appel?.init?.body))).toEqual({ gym_nom: "BlocParty" });
    });
    expect(await screen.findByText("Kilter indisponible")).toBeTruthy();
    expect(screen.getByText("Salle pleine")).toBeTruthy();
    expect(screen.getByText("Section fermée")).toBeTruthy();
    expect(screen.getByText("Fatigue")).toBeTruthy();
  });

  test("un chip « Kilter indisponible » absent quand la salle n'est pas équipée", async () => {
    globalThis.fetch = fetchSimule(["foule", "section_fermee", "fatigue", "meteo"]);
    renderHome();
    fireEvent.click(await screen.findByText("Discuter / choisir"));
    fireEvent.click(await screen.findByText("Quelque chose bloque"));

    expect(await screen.findByText("Météo")).toBeTruthy();
    expect(screen.queryByText("Kilter indisponible")).toBeNull();
  });

  test("un blocage déclaré en texte libre dans le chat appelle POST /adapter", async () => {
    globalThis.fetch = fetchSimule();
    renderHome();
    fireEvent.click(await screen.findByText("Discuter / choisir"));
    fireEvent.click(await screen.findByText("Quelque chose bloque"));
    fireEvent.change(await screen.findByLabelText(/Déclare ce qui bloque/u), {
      target: { value: "Le Kilter est pris" },
    });
    fireEvent.click(screen.getByText("Déclarer le blocage"));

    await waitFor(() => {
      const appel = appels.find((a) => a.url.endsWith("/api/v1/seance/adapter"));
      expect(appel).toBeTruthy();
      expect(JSON.parse(String(appel?.init?.body))).toEqual({
        seance_id: 1,
        blocage: "Le Kilter est pris",
      });
    });
    // Les 2 adaptations proposées s'affichent, chacune avec sa variable unique.
    expect(
      await screen.findByText("Lecture de voie à la place du bloc bloqué — palier 3")
    ).toBeTruthy();
    expect(
      screen.getByText("Travail de placement des pieds à la place du bloc bloqué — palier 3")
    ).toBeTruthy();
  });

  test("un chip 2 taps déclare le blocage canonique", async () => {
    globalThis.fetch = fetchSimule();
    renderHome();
    fireEvent.click(await screen.findByText("Discuter / choisir"));
    fireEvent.click(await screen.findByText("Quelque chose bloque"));
    fireEvent.click(await screen.findByText("Kilter indisponible"));

    await waitFor(() => {
      const appel = appels.find((a) => a.url.endsWith("/api/v1/seance/adapter"));
      expect(JSON.parse(String(appel?.init?.body))).toEqual({
        seance_id: 1,
        blocage: "kilter",
      });
    });
  });

  test("le choix d'adaptation est enregistré dans la séance", async () => {
    globalThis.fetch = fetchSimule();
    renderHome();
    fireEvent.click(await screen.findByText("Discuter / choisir"));
    fireEvent.click(await screen.findByText("Quelque chose bloque"));
    fireEvent.click(await screen.findByText("Kilter indisponible"));
    fireEvent.click(
      await screen.findByText("Lecture de voie à la place du bloc bloqué — palier 3")
    );

    await waitFor(() => {
      const appel = appels.find((a) => a.url.endsWith("/api/v1/seance/adaptation"));
      expect(appel).toBeTruthy();
      expect(JSON.parse(String(appel?.init?.body))).toEqual({
        seance_id: 1,
        adaptation: "Lecture de voie à la place du bloc bloqué — palier 3",
      });
    });
    expect(await screen.findByText(/adaptation enregistrée/u)).toBeTruthy();
  });
});
