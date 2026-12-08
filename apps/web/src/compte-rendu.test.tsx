import { afterEach, beforeEach, describe, expect, mock, test } from "bun:test";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";

import { CompteRendu } from "./compte-rendu";

/**
 * La saisie du compte rendu (CR) rapide (ticket #4) : chips pré-remplies (palier, chutes, pompe
 * par série, repos réels) + gros CTA « Valider le CR » en thumb zone basse → parcours simulé en
 * un tap quand tout est conforme (< 30 s sur mobile, à une main). PAS le chat (ticket #56).
 */

const reponse = (data: unknown, statut = 200) =>
  new Response(JSON.stringify(data), {
    status: statut,
    headers: { "Content-Type": "application/json" },
  });

const ETAT_CYCLE = {
  seance_id: 7,
  statut: "realisee",
  palier_avant: "2",
  palier_apres: "3",
  repos_allonge: false,
  recuperation_restante_minutes: 2880,
};

interface Appel {
  url: string;
  init?: RequestInit;
}

let appels: Appel[];
let onValideAppele: unknown;
const vraiFetch = globalThis.fetch;

beforeEach(() => {
  appels = [];
  onValideAppele = undefined;
  globalThis.fetch = mock(async (url: unknown, init?: RequestInit) => {
    appels.push({ url: String(url), init });
    if (String(url).endsWith("/api/v1/seance/cr")) return reponse(ETAT_CYCLE);
    return reponse({});
  }) as unknown as typeof fetch;
});

afterEach(() => {
  cleanup();
  globalThis.fetch = vraiFetch;
});

const rendre = () =>
  render(
    <CompteRendu
      seanceId={7}
      palierActuel="2"
      palierPropose="3"
      onValide={(cr) => {
        onValideAppele = cr;
      }}
    />
  );

describe("saisie du CR rapide (ticket #4)", () => {
  test("le bouton « Compte rendu » ouvre un bottom-sheet avec les chips pré-remplies", async () => {
    rendre();

    fireEvent.click(screen.getByRole("button", { name: "Compte rendu" }));

    const dialog = await screen.findByRole("dialog", { name: "Compte rendu de séance" });
    expect(dialog.getAttribute("aria-modal")).toBe("false");
    // Palier proposé pré-sélectionné, 0 chute pré-sélectionné, pompe à 5/10 par défaut.
    expect(screen.getByRole("button", { name: "3" }).getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByRole("button", { name: "0" }).getAttribute("aria-pressed")).toBe("true");
    expect((screen.getByLabelText("Pompe série 1") as HTMLInputElement).value).toBe("5");
    expect((screen.getByLabelText("Pompe série 4") as HTMLInputElement).value).toBe("5");
    // Gros CTA en thumb zone basse.
    expect(screen.getByRole("button", { name: "Valider le CR" })).toBeTruthy();
  });

  test("parcours simulé < 30 s : ouvrir → « Valider le CR » direct appelle POST /seance/cr avec les défauts", async () => {
    rendre();

    fireEvent.click(screen.getByRole("button", { name: "Compte rendu" }));
    fireEvent.click(await screen.findByRole("button", { name: "Valider le CR" }));

    await waitFor(() => {
      const appel = appels.find((a) => a.url.endsWith("/api/v1/seance/cr"));
      expect(appel).toBeTruthy();
      expect(appel?.init?.method).toBe("POST");
      expect(JSON.parse(String(appel?.init?.body))).toEqual({
        seance_id: 7,
        palier: "3",
        chutes: 0,
        pompe_par_serie: [5, 5, 5, 5],
        repos_reels_minutes: 180,
        duree_minutes: 60,
      });
    });
    // Le nouvel état du cycle est affiché et le badge de la home sera rafraîchi.
    expect(await screen.findByText(/palier 3/u)).toBeTruthy();
    expect(onValideAppele).toEqual(ETAT_CYCLE);
  });

  test("ajuster les chutes à 1 puis valider envoie chutes: 1", async () => {
    rendre();

    fireEvent.click(screen.getByRole("button", { name: "Compte rendu" }));
    fireEvent.click(await screen.findByRole("button", { name: "1" }));
    fireEvent.change(screen.getByLabelText("Pompe série 2"), { target: { value: "8" } });
    fireEvent.click(screen.getByRole("button", { name: "Valider le CR" }));

    await waitFor(() => {
      const appel = appels.find((a) => a.url.endsWith("/api/v1/seance/cr"));
      const body = JSON.parse(String(appel?.init?.body));
      expect(body.chutes).toBe(1);
      expect(body.pompe_par_serie).toEqual([5, 8, 5, 5]);
    });
  });

  test("un échec du POST /cr (400) affiche une erreur visible, pas d'échec silencieux", async () => {
    globalThis.fetch = mock(async (url: unknown, init?: RequestInit) => {
      appels.push({ url: String(url), init });
      return reponse({ detail: "48 h de récup minimum entre deux séances." }, 400);
    }) as unknown as typeof fetch;
    rendre();

    fireEvent.click(screen.getByRole("button", { name: "Compte rendu" }));
    fireEvent.click(await screen.findByRole("button", { name: "Valider le CR" }));

    const alerte = await screen.findByRole("alert");
    expect(alerte.textContent).toContain("48 h de récup minimum");
    expect(onValideAppele).toBeUndefined();
  });

  test("sans séance du jour (seanceId null), le CTA est désactivé", async () => {
    render(
      <CompteRendu
        seanceId={null}
        palierActuel="1"
        palierPropose="1"
        onValide={() => undefined}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: "Compte rendu" }));

    const cta = (await screen.findByRole("button", { name: "Valider le CR" })) as HTMLButtonElement;
    expect(cta.disabled).toBe(true);
  });
});
