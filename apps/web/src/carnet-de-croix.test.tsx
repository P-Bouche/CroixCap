import { describe, expect, spyOn, test } from "bun:test";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { CarnetDeCroix } from "./carnet-de-croix";

const ENTREE_CROIX = {
  id: 2,
  voie: "La Bleue",
  lieu: "BlocParty",
  date: "2026-12-07",
  realisation: "croix",
  note: "après 3 essais",
};
const ENTREE_FLASH = {
  id: 1,
  voie: "La Verte",
  lieu: "Annot",
  date: "2026-12-06",
  realisation: "flash",
  note: "",
};

const reponseJson = (body: unknown, statut = 200): Response =>
  new Response(JSON.stringify(body), {
    status: statut,
    headers: { "content-type": "application/json" },
  });

describe("CarnetDeCroix", () => {
  test("affiche le carnet chargé depuis l'API, croix et flash distinguées", async () => {
    const fetchStub = spyOn(globalThis, "fetch").mockImplementation(
      (async () => reponseJson([ENTREE_CROIX, ENTREE_FLASH])) as unknown as typeof fetch
    );

    render(<CarnetDeCroix />);

    expect(await screen.findByText("La Bleue")).toBeTruthy();
    expect(screen.getByText("La Verte")).toBeTruthy();
    expect(screen.getByText("Croix")).toBeTruthy();
    expect(screen.getByText("Flash")).toBeTruthy();
    expect(screen.getByText(/BlocParty/u)).toBeTruthy();
    expect(screen.getByText(/après 3 essais/u)).toBeTruthy();
    expect(fetchStub).toHaveBeenCalledWith("/api/v1/ticklist");
  });

  test("saisir une croix via le chat l'envoie à l'API et l'ajoute en tête de liste", async () => {
    const appels: { url: string; init?: RequestInit }[] = [];
    spyOn(globalThis, "fetch").mockImplementation(
      (async (url: RequestInfo | URL, init?: RequestInit) => {
        appels.push({ url: String(url), init });
        if (init?.method === "POST") return reponseJson(ENTREE_CROIX);
        return reponseJson([ENTREE_FLASH]);
      }) as typeof fetch
    );

    render(<CarnetDeCroix />);
    await screen.findByText("La Verte");

    fireEvent.click(screen.getByRole("button", { name: "Ajouter une croix" }));
    fireEvent.change(screen.getByLabelText("Voie"), { target: { value: "La Bleue" } });
    fireEvent.change(screen.getByLabelText("Lieu"), { target: { value: "BlocParty" } });
    fireEvent.change(screen.getByLabelText("Note"), { target: { value: "après 3 essais" } });
    fireEvent.click(screen.getByRole("button", { name: "Croix" }));
    fireEvent.click(screen.getByRole("button", { name: "Enregistrer" }));

    await waitFor(() => expect(screen.getByText("La Bleue")).toBeTruthy());
    const post = appels.find((a) => a.init?.method === "POST");
    expect(post?.url).toBe("/api/v1/ticklist");
    const body = JSON.parse(String(post?.init?.body)) as Record<string, string>;
    expect(body.voie).toBe("La Bleue");
    expect(body.lieu).toBe("BlocParty");
    expect(body.realisation).toBe("croix");
    expect(body.note).toBe("après 3 essais");
    expect(body.date).toMatch(/^\d{4}-\d{2}-\d{2}$/u);
  });

  test("saisir un flash via le chat envoie realisation=flash", async () => {
    const appels: { init?: RequestInit }[] = [];
    spyOn(globalThis, "fetch").mockImplementation(
      (async (_url: RequestInfo | URL, init?: RequestInit) => {
        appels.push({ init });
        if (init?.method === "POST") return reponseJson(ENTREE_FLASH);
        return reponseJson([]);
      }) as typeof fetch
    );

    render(<CarnetDeCroix />);
    fireEvent.click(await screen.findByRole("button", { name: "Ajouter une croix" }));
    fireEvent.change(screen.getByLabelText("Voie"), { target: { value: "La Verte" } });
    fireEvent.change(screen.getByLabelText("Lieu"), { target: { value: "Annot" } });
    fireEvent.click(screen.getByRole("button", { name: "Flash" }));
    fireEvent.click(screen.getByRole("button", { name: "Enregistrer" }));

    await waitFor(() => expect(appelsPost(appels).length).toBe(1));
    const post = appelsPost(appels)[0];
    expect(post?.init?.body).toBeDefined();
    const body = JSON.parse(String(post?.init?.body)) as Record<string, string>;
    expect(body.realisation).toBe("flash");
  });

  test("affiche un message quand l'API refuse la saisie", async () => {
    spyOn(globalThis, "fetch").mockImplementation(
      (async (_url: RequestInfo | URL, init?: RequestInit) =>
        init?.method === "POST"
          ? reponseJson({ detail: "réalisation inconnue" }, 422)
          : reponseJson([])) as typeof fetch
    );

    render(<CarnetDeCroix />);
    fireEvent.click(await screen.findByRole("button", { name: "Ajouter une croix" }));
    fireEvent.change(screen.getByLabelText("Voie"), { target: { value: "La Rouge" } });
    fireEvent.change(screen.getByLabelText("Lieu"), { target: { value: "BlocParty" } });
    fireEvent.click(screen.getByRole("button", { name: "Enregistrer" }));

    expect(await screen.findByText(/réalisation inconnue/u)).toBeTruthy();
  });
});

const appelsPost = (appels: { init?: RequestInit }[]): { init?: RequestInit }[] =>
  appels.filter((a) => a.init?.method === "POST");

describe("CarnetDeCroix — synchro", () => {
  test("le bouton Synchroniser Oblyk importe puis recharge le carnet et affiche le bilan", async () => {
    const appels: { url: string; init?: RequestInit }[] = [];
    spyOn(globalThis, "fetch").mockImplementation(
      (async (url: RequestInfo | URL, init?: RequestInit) => {
        appels.push({ url: String(url), init });
        if (String(url).endsWith("/oblyk/import"))
          return reponseJson({ importes: 1, ignores: 1 });
        return reponseJson([ENTREE_FLASH]);
      }) as typeof fetch
    );

    render(<CarnetDeCroix />);
    await screen.findByText("La Verte");

    fireEvent.click(screen.getByRole("button", { name: "Synchroniser Oblyk" }));

    expect(await screen.findByRole("status")).toBeTruthy();
    expect(screen.getByRole("status").textContent).toContain("1 importée(s), 1 déjà au carnet");
    const post = appels.find((a) => a.url.endsWith("/oblyk/import"));
    expect(post?.init?.method).toBe("POST");
    // Le carnet est rechargé après l'import.
    expect(appels.filter((a) => a.url.endsWith("/ticklist")).length).toBe(2);
  });

  test("le bouton Exporter 8a.nu récupère le CSV et déclenche son téléchargement", async () => {
    const appels: string[] = [];
    spyOn(globalThis, "fetch").mockImplementation(
      (async (url: RequestInfo | URL) => {
        appels.push(String(url));
        if (String(url).endsWith("/8anu/export"))
          return new Response("Date,Route,Crag,Style,Notes\n2026-12-07,La Bleue,BlocParty,RP,", {
            status: 200,
            headers: { "content-type": "text/csv" },
          });
        return reponseJson([ENTREE_CROIX]);
      }) as typeof fetch
    );
    const clics: string[] = [];
    const createObjectURL = globalThis.URL.createObjectURL;
    const revokeObjectURL = globalThis.URL.revokeObjectURL;
    globalThis.URL.createObjectURL = () => "blob:export-8anu";
    globalThis.URL.revokeObjectURL = () => {};
    const clickOriginal = globalThis.HTMLAnchorElement.prototype.click;
    spyOn(globalThis.HTMLAnchorElement.prototype, "click").mockImplementation(function (
      this: HTMLAnchorElement
    ) {
      clics.push(this.download);
    });

    render(<CarnetDeCroix />);
    await screen.findByText("La Bleue");

    fireEvent.click(screen.getByRole("button", { name: /Exporter 8a\.nu/u }));

    await waitFor(() => expect(clics.length).toBe(1));
    expect(appels.some((u) => u.endsWith("/8anu/export"))).toBe(true);
    expect(clics[0]).toMatch(/^carnet-de-croix-\d{4}-\d{2}-\d{2}\.csv$/u);
    globalThis.URL.createObjectURL = createObjectURL;
    globalThis.URL.revokeObjectURL = revokeObjectURL;
    globalThis.HTMLAnchorElement.prototype.click = clickOriginal;
  });
});
