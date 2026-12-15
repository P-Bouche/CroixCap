import { afterEach, beforeEach, describe, expect, mock, test } from "bun:test";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";

import { Home } from "./croixcap";

const PROPOSITION = {
  gym_nom: "BlocParty",
  palier_actuel: "2",
  palier_propose: "3",
  recuperation_restante_minutes: 0,
  repos_allonge: false,
  blocages_suggeres: ["foule", "section_fermee", "fatigue", "kilter_indisponible"],
  options: [
    {
      titre: "4x4 — palier 3",
      description: "4 séries de 4 voies calibrées sur les bleus (jamais les rouges), palier 3.",
      palier: "3",
      duree_minutes: 60,
      exercices: ["Échauffement technique", "4x4", "Descente + étirements"],
      seance_id: 1,
      statut: "proposee",
    },
    {
      titre: "Volume continu",
      description: "Volume continu calibré sur les bleus (jamais les rouges).",
      palier: "3",
      duree_minutes: 45,
      exercices: ["Échauffement technique", "Volume continu", "Descente + étirements"],
      seance_id: 2,
      statut: "proposee",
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

const PROPOSITION_ADAPTATION = {
  seance_id: 1,
  gym_nom: "BlocParty",
  blocage: "kilter_indisponible",
  blocages_suggeres: ["foule", "section_fermee", "fatigue", "kilter_indisponible"],
  adaptations: [
    {
      titre: "Bloc Kilter → Lecture de voie",
      description:
        "Le Kilter est indisponible : le bloc est remplacé par « Lecture de voie », même domaine (Technique), sans équipement requis.",
      variable: "bloc Kilter remplacé par « Lecture de voie »",
      exercices: ["Échauffement technique", "4x4", "Lecture de voie", "Descente + étirements"],
    },
    {
      titre: "Séance sans Kilter",
      description: "Le Kilter est indisponible : le bloc Kilter est retiré.",
      variable: "bloc Kilter retiré",
      exercices: ["Échauffement technique", "4x4", "Descente + étirements"],
    },
  ],
};

let appels: Appel[];
let etatDuJour = PROPOSITION;
const vraiFetch = globalThis.fetch;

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
  etatDuJour = PROPOSITION;
  globalThis.fetch = mock(async (url: unknown, init?: RequestInit) => {
    appels.push({ url: String(url), init });
    const chemin = String(url);
    const methode = init?.method ?? "GET";
    if (chemin.endsWith("/api/v1/seance/adapter")) {
      const body = JSON.parse(String(init?.body));
      if (body.texte_libre === "ariencompris") {
        return new Response(JSON.stringify({ detail: "Blocage non reconnu : « arienchpris »." }), {
          status: 400,
          headers: { "Content-Type": "application/json" },
        });
      }
      return reponse(PROPOSITION_ADAPTATION);
    }
    if (chemin.endsWith("/api/v1/seance/adaptation/choisir")) {
      return reponse({
        seance_id: 1,
        adaptation_choisie: "Bloc Kilter → Lecture de voie",
        blocages: ["kilter_indisponible"],
      });
    }
    if (chemin.endsWith("/api/v1/seance/choisir")) {
      // Le choix persiste côté serveur : le prochain GET renvoie la séance « choisie ».
      const body = JSON.parse(String(init?.body));
      etatDuJour = {
        ...PROPOSITION,
        options: PROPOSITION.options
          .filter((o) => o.seance_id === body.seance_id)
          .map((o) => ({ ...o, statut: "choisie" })),
      };
      return reponse({ seance_id: body.seance_id, gym_nom: "BlocParty", palier: "3" });
    }
    if (chemin.endsWith("/api/v1/seance/proposer")) return reponse(PROPOSITION);
    if (chemin.endsWith("/api/v1/ticklist") && methode === "POST") {
      const body = JSON.parse(String(init?.body));
      return reponse({ id: 42, ...body });
    }
    if (chemin.endsWith("/api/v1/chat/message")) {
      const body = JSON.parse(String(init?.body));
      if (body.message === "choisis pour moi") {
        return reponse({
          reponse: "Je te propose le 4x4 — palier 3.",
          action: {
            type: "choisir",
            seance_id: 1,
            blocage: null,
            texte_libre: null,
            gym_nom: null,
            voie: null,
            lieu: null,
            realisation: null,
            note: null,
          },
        });
      }
      if (body.message === "j'ai fait la bleue") {
        return reponse({
          reponse: "J'enregistre ta croix sur « La Bleue » à BlocParty.",
          action: {
            type: "croix",
            seance_id: null,
            blocage: null,
            texte_libre: null,
            gym_nom: null,
            voie: "La Bleue",
            lieu: "BlocParty",
            realisation: "croix",
            note: "après 3 essais",
          },
        });
      }
      return reponse({ reponse: "Réponse du chatbot.", action: null });
    }
    return reponse(etatDuJour);
  }) as unknown as typeof fetch;
});

afterEach(() => {
  cleanup();
  globalThis.fetch = vraiFetch;
});

describe("écran principal — contrat de vision (Vague 1, #74, docs/PRODUCT.md)", () => {
  test("ordre du contrat : carte « Prochaine séance », puis champ de texte, puis accès discret en dessous", async () => {
    // Contrat de l'écran principal : (1) carte prochaine séance, (2) champ de texte, (3) accès
    // discret au reste en dessous — jamais en navigation de premier niveau.
    const { container } = renderHome();

    const carte = await screen.findByText("Prochaine séance");
    const champ = screen.getByLabelText("Message");
    const pied = container.querySelector("footer");
    expect(pied).toBeTruthy();

    // La carte précède le champ de texte, qui précède le pied de page.
    expect(carte.compareDocumentPosition(champ) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(carte.compareDocumentPosition(pied!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(champ.compareDocumentPosition(pied!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  test("aucun lien de navigation de premier niveau dans le header (accès discret uniquement en pied de page)", async () => {
    const { container } = renderHome();

    const header = container.querySelector("header");
    expect(header).toBeTruthy();
    expect(within(header!).queryByRole("link")).toBeNull();

    const pied = container.querySelector("footer");
    expect(within(pied!).getByRole("link", { name: "Cycle & profil" }).getAttribute("href")).toBe("/cycle");
    expect(
      within(pied!).getByRole("link", { name: "Carnet de croix" }).getAttribute("href")
    ).toBe("/carnet-de-croix");
  });

  test("le badge affiche « Fin de cycle — re-noter le radar » quand le cycle est terminé", async () => {
    etatDuJour = { ...PROPOSITION, fin_de_cycle: true };
    renderHome();

    expect(await screen.findByText(/Fin de cycle — re-noter le radar/u)).toBeTruthy();
  });

  test("la carte « Prochaine séance » et le badge du cycle sont visibles sans ouvrir le chat", async () => {
    renderHome();

    expect(await screen.findByText("Prochaine séance")).toBeTruthy();
    expect(await screen.findByText(/Palier 2 · récup OK/u)).toBeTruthy();
    // Les 2 options proposées sont lisibles d’un coup d’œil, aucune dialog ouverte.
    expect(screen.getAllByText("4x4 — palier 3").length).toBeGreaterThan(0);
    expect(screen.getByText("Volume continu")).toBeTruthy();
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  test("le champ de texte du chat est directement sur l’écran principal, sans ouvrir de dialog", async () => {
    // Vague 1 : le chat n'est plus derrière un bouton « Discuter » — transcript + champ + Envoyer inline.
    renderHome();

    expect(await screen.findByLabelText("Message")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Envoyer" })).toBeTruthy();
    expect(screen.getByLabelText("Messages du chat")).toBeTruthy();
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  test("le chat s’ouvre en bottom-sheet non modale : la home reste visible au-dessus", async () => {
    renderHome();

    fireEvent.click(await screen.findByText("Choisir"));

    const dialog = screen.getByRole("dialog");
    expect(dialog.getAttribute("aria-modal")).toBe("false");
    // Non modale : la carte reste présente derrière.
    expect(screen.getByText("Prochaine séance")).toBeTruthy();
  });

  test("choisir une option dans le chat appelle POST /api/v1/seance/choisir", async () => {
    renderHome();
    fireEvent.click(await screen.findByText("Choisir"));
    fireEvent.click(await screen.findByText("4x4 — palier 3", { selector: "button" }));

    await waitFor(() => {
      const appel = appels.find((a) => a.url.endsWith("/api/v1/seance/choisir"));
      expect(appel).toBeTruthy();
      expect(appel?.init?.method).toBe("POST");
      expect(JSON.parse(String(appel?.init?.body))).toEqual({ seance_id: 1 });
    });
  });

  test("le chargement initial de la home est un GET lecture seule sur /du-jour", async () => {
    renderHome();

    await screen.findByText("Prochaine séance");

    const appel = appels.find((a) => a.url.endsWith("/api/v1/seance/du-jour"));
    expect(appel).toBeTruthy();
    expect(appel?.init?.method ?? "GET").toBe("GET");
    expect(appel?.init?.body).toBeUndefined();
  });

  test("proposer dans une autre salle passe par POST /proposer (nom + état du jour)", async () => {
    renderHome();
    fireEvent.click(await screen.findByText("Choisir"));
    fireEvent.change(screen.getByLabelText(/Nom de la salle/u), {
      target: { value: "Annot" },
    });
    fireEvent.click(screen.getByLabelText(/Kilter disponible/u));
    fireEvent.click(screen.getByText("Proposer dans cette salle"));

    await waitFor(() => {
      const appel = appels.find((a) => a.url.endsWith("/api/v1/seance/proposer"));
      expect(appel).toBeTruthy();
      expect(appel?.init?.method).toBe("POST");
      const body = JSON.parse(String(appel?.init?.body));
      expect(body.gym_nom).toBe("Annot");
      expect(body.etat_du_jour.kilter_disponible).toBe(false);
    });
  });

  test("après le choix, le badge « — choisie » survit au refetch", async () => {
    renderHome();
    fireEvent.click(await screen.findByText("Choisir"));
    fireEvent.click(await screen.findByText("4x4 — palier 3", { selector: "button" }));

    expect(await screen.findByText(/— choisie/u)).toBeTruthy();
    // Le refetch (GET) a été déclenché après le choix.
    await waitFor(() => {
      expect(appels.filter((a) => a.url.endsWith("/api/v1/seance/du-jour")).length).toBe(2);
    });
    expect(screen.getByText(/— choisie/u)).toBeTruthy();
  });

  test("le menu « Choisir » reste accessible en un geste depuis l’écran principal (rien n’est supprimé, Vague 1)", async () => {
    renderHome();

    expect(await screen.findByRole("button", { name: "Choisir" })).toBeTruthy();
  });

  test("le panneau reste un bottom-sheet en mobile et devient un panneau latéral fixe à droite en md+", async () => {
    renderHome();
    fireEvent.click(await screen.findByRole("button", { name: "Choisir" }));

    const dialog = screen.getByRole("dialog");
    const classes = dialog.className;
    // Mobile (base) : bottom-sheet ancré en bas, pleine largeur.
    expect(classes).toContain("inset-x-0");
    expect(classes).toContain("bottom-0");
    // Desktop (md+) : panneau latéral fixe à droite, pleine hauteur.
    expect(classes).toContain("md:inset-y-0");
    expect(classes).toContain("md:right-0");
    expect(classes).toContain("md:inset-x-auto");
  });

  test("la home porte un lien discret vers le carnet de croix en pied de page", () => {
    const { container } = renderHome();
    const pied = container.querySelector("footer");
    const lien = within(pied!).getByRole("link", { name: "Carnet de croix" });
    expect(lien.getAttribute("href")).toBe("/carnet-de-croix");
  });
});

describe("adaptation d’un blocage, contextuelle à la salle", () => {
  test("les chips proposées sont celles de la salle du jour (Kilter indisponible, pas Météo)", async () => {
    renderHome();
    fireEvent.click(await screen.findByText("Choisir"));
    fireEvent.click(screen.getByText("Quelque chose bloque"));

    expect(await screen.findByText("Kilter indisponible")).toBeTruthy();
    expect(screen.getByText("Salle pleine")).toBeTruthy();
    expect(screen.queryByText("Météo")).toBeNull();
  });

  test("déclarer un blocage via une chip propose les adaptations, puis le choix est enregistré", async () => {
    renderHome();
    fireEvent.click(await screen.findByText("Choisir"));
    fireEvent.click(screen.getByText("Quelque chose bloque"));
    fireEvent.click(await screen.findByText("Kilter indisponible"));

    await waitFor(() => {
      const appel = appels.find((a) => a.url.endsWith("/api/v1/seance/adapter"));
      expect(appel).toBeTruthy();
      expect(JSON.parse(String(appel?.init?.body))).toEqual({
        seance_id: 1,
        blocage: "kilter_indisponible",
      });
    });

    // Le bloc d'ajustement est rendu sous la carte ET dans la sheet : on cible la sheet ouverte.
    const dialog = screen.getByRole("dialog");
    fireEvent.click(
      await within(dialog).findByText("Bloc Kilter → Lecture de voie", { selector: "button" })
    );

    await waitFor(() => {
      const appel = appels.find((a) => a.url.endsWith("/api/v1/seance/adaptation/choisir"));
      expect(appel).toBeTruthy();
      expect(JSON.parse(String(appel?.init?.body))).toEqual({ seance_id: 1, index: 0 });
    });
    // Le badge « — choisie » est posé (carte et sheet peuvent tous deux l'afficher).
    expect((await screen.findAllByText(/— choisie/u)).length).toBeGreaterThan(0);
  });

  test("déclaration en texte libre dans le chat", async () => {
    renderHome();
    fireEvent.click(await screen.findByText("Choisir"));
    fireEvent.click(screen.getByText("Quelque chose bloque"));
    fireEvent.change(screen.getByLabelText(/Ou en texte libre/u), {
      target: { value: "Le kilter est en panne" },
    });
    fireEvent.click(screen.getByText("Déclarer"));

    await waitFor(() => {
      const appel = appels.find((a) => a.url.endsWith("/api/v1/seance/adapter"));
      expect(appel).toBeTruthy();
      expect(JSON.parse(String(appel?.init?.body))).toEqual({
        seance_id: 1,
        texte_libre: "Le kilter est en panne",
      });
    });
  });

  test("un texte libre non reconnu affiche une erreur visible (pas d'échec silencieux)", async () => {
    renderHome();
    fireEvent.click(await screen.findByText("Choisir"));
    fireEvent.click(screen.getByText("Quelque chose bloque"));
    fireEvent.change(screen.getByLabelText(/Ou en texte libre/u), {
      target: { value: "ariencompris" },
    });
    fireEvent.click(screen.getByText("Déclarer"));

    expect(await screen.findByText(/Blocage non reconnu/u)).toBeTruthy();
  });
});

describe("chatbot ancré (ticket #39)", () => {
  test("le chat est inline sur l’écran principal : champ « Message » présent sans aucune dialog (Vague 1, #74)", async () => {
    renderHome();

    expect(await screen.findByLabelText("Message")).toBeTruthy();
    expect(screen.queryByRole("dialog", { name: "Chat" })).toBeNull();
  });

  test("envoyer un message appelle POST /api/v1/chat/message et affiche la réponse", async () => {
    renderHome();
    fireEvent.change(screen.getByLabelText("Message"), {
      target: { value: "Où j'en suis ?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Envoyer" }));

    expect(await screen.findByText("Réponse du chatbot.")).toBeTruthy();
    await waitFor(() => {
      const appel = appels.find((a) => a.url.endsWith("/api/v1/chat/message"));
      expect(appel?.init?.method).toBe("POST");
      expect(JSON.parse(String(appel?.init?.body))).toEqual({ message: "Où j'en suis ?" });
    });
  });

  test("une action en attente n'est écrite qu'après confirmation par tap", async () => {
    renderHome();
    fireEvent.change(screen.getByLabelText("Message"), {
      target: { value: "choisis pour moi" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Envoyer" }));

    // L'action est proposée mais PAS encore écrite.
    const confirmer = await screen.findByRole("button", { name: /Confirmer — choisir/u });
    expect(appels.find((a) => a.url.endsWith("/api/v1/seance/choisir"))).toBeUndefined();

    fireEvent.click(confirmer);

    await waitFor(() => {
      const appel = appels.find((a) => a.url.endsWith("/api/v1/seance/choisir"));
      expect(appel).toBeTruthy();
      expect(JSON.parse(String(appel?.init?.body))).toEqual({ seance_id: 1 });
    });
    expect(await screen.findByText(/Confirmée — choisir/u)).toBeTruthy();
  });

  test("une action « croix » en attente appelle POST /api/v1/ticklist après confirmation par tap", async () => {
    renderHome();
    fireEvent.change(screen.getByLabelText("Message"), {
      target: { value: "j'ai fait la bleue" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Envoyer" }));

    // L'action est proposée mais PAS encore écrite dans le carnet de croix.
    const confirmer = await screen.findByRole("button", { name: /Confirmer — croix/u });
    expect(appels.find((a) => a.url.endsWith("/api/v1/ticklist"))).toBeUndefined();

    fireEvent.click(confirmer);

    await waitFor(() => {
      const appel = appels.find((a) => a.url.endsWith("/api/v1/ticklist"));
      expect(appel).toBeTruthy();
      expect(appel?.init?.method).toBe("POST");
      const body = JSON.parse(String(appel?.init?.body));
      expect(body.voie).toBe("La Bleue");
      expect(body.lieu).toBe("BlocParty");
      expect(body.realisation).toBe("croix");
      expect(body.note).toBe("après 3 essais");
      expect(body.date).toMatch(/^\d{4}-\d{2}-\d{2}$/u);
    });
    expect(await screen.findByText(/Confirmée — croix/u)).toBeTruthy();
  });

  test("une action « blocage » en attente appelle POST /seance/adapter après confirmation par tap", async () => {
    // Ticket #39 : le chat formule l'action, le workflow écrit après confirmation.
    globalThis.fetch = mock(async (url: unknown, init?: RequestInit) => {
      appels.push({ url: String(url), init });
      const chemin = String(url);
      if (chemin.endsWith("/api/v1/chat/message")) {
        return reponse({
          reponse: "Le Kilter est en panne, je déclare le blocage.",
          action: {
            type: "blocage",
            seance_id: 1,
            blocage: "kilter_indisponible",
            texte_libre: null,
            gym_nom: null,
            voie: null,
            lieu: null,
            realisation: null,
            note: null,
          },
        });
      }
      if (chemin.endsWith("/api/v1/seance/adapter")) return reponse(PROPOSITION_ADAPTATION);
      return reponse(PROPOSITION);
    }) as unknown as typeof fetch;

    renderHome();
    fireEvent.change(screen.getByLabelText("Message"), {
      target: { value: "le kilter est en panne" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Envoyer" }));

    const confirmer = await screen.findByRole("button", { name: /Confirmer — blocage/u });
    expect(appels.find((a) => a.url.endsWith("/api/v1/seance/adapter"))).toBeUndefined();

    fireEvent.click(confirmer);

    await waitFor(() => {
      const appel = appels.find((a) => a.url.endsWith("/api/v1/seance/adapter"));
      expect(appel).toBeTruthy();
      expect(appel?.init?.method).toBe("POST");
      expect(JSON.parse(String(appel?.init?.body))).toEqual({
        seance_id: 1,
        blocage: "kilter_indisponible",
      });
    });
    expect(await screen.findByText(/Confirmée — blocage/u)).toBeTruthy();
  });

  test("une action « proposer » en attente appelle POST /seance/proposer avec la salle après confirmation", async () => {
    // Ticket #39 : « proposer dans une autre salle » via le chat passe par le même endpoint que le menu.
    globalThis.fetch = mock(async (url: unknown, init?: RequestInit) => {
      appels.push({ url: String(url), init });
      const chemin = String(url);
      if (chemin.endsWith("/api/v1/chat/message")) {
        return reponse({
          reponse: "Je te propose une séance à Annot.",
          action: {
            type: "proposer",
            seance_id: null,
            blocage: null,
            texte_libre: null,
            gym_nom: "Annot",
            voie: null,
            lieu: null,
            realisation: null,
            note: null,
          },
        });
      }
      if (chemin.endsWith("/api/v1/seance/proposer")) return reponse(PROPOSITION);
      return reponse(PROPOSITION);
    }) as unknown as typeof fetch;

    renderHome();
    fireEvent.change(screen.getByLabelText("Message"), {
      target: { value: "propose à Annot" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Envoyer" }));

    const confirmer = await screen.findByRole("button", { name: /Confirmer — proposer/u });
    expect(appels.find((a) => a.url.endsWith("/api/v1/seance/proposer"))).toBeUndefined();

    fireEvent.click(confirmer);

    await waitFor(() => {
      const appel = appels.find((a) => a.url.endsWith("/api/v1/seance/proposer"));
      expect(appel).toBeTruthy();
      expect(appel?.init?.method).toBe("POST");
      expect(JSON.parse(String(appel?.init?.body))).toEqual({ gym_nom: "Annot" });
    });
    expect(await screen.findByText(/Confirmée — proposer/u)).toBeTruthy();
  });

  test("un échec du chat (503) affiche le message d’erreur du serveur dans le fil", async () => {
    // Ticket #39, scénario qui casse : pas d'échec silencieux côté chat.
    globalThis.fetch = mock(async (url: unknown, init?: RequestInit) => {
      appels.push({ url: String(url), init });
      if (String(url).endsWith("/api/v1/chat/message")) {
        return new Response(
          JSON.stringify({ detail: "Le chatbot n'est pas configuré (pas de crédentiel Mistral)." }),
          { status: 503, headers: { "Content-Type": "application/json" } }
        );
      }
      return reponse(PROPOSITION);
    }) as unknown as typeof fetch;

    renderHome();
    fireEvent.change(screen.getByLabelText("Message"), { target: { value: "hello" } });
    fireEvent.click(screen.getByRole("button", { name: "Envoyer" }));

    expect(await screen.findByText(/pas configuré/u)).toBeTruthy();
  });

  test("un échec de confirmation d'action chat affiche une erreur visible (role=alert) sur l'écran principal", async () => {
    // Ticket #57 (revue du front audit, finding PR #63), adapté Vague 1 (#74) : le chat étant inline,
    // si la confirmation par tap d'une action en attente échoue (ex. POST /seance/choisir en 400),
    // l'erreur doit être visible sur l'écran principal (role=alert avec le détail de l'API) — pas
    // d'échec silencieux — et l'action ne doit PAS passer « Confirmée ».
    globalThis.fetch = mock(async (url: unknown, init?: RequestInit) => {
      appels.push({ url: String(url), init });
      const chemin = String(url);
      if (chemin.endsWith("/api/v1/chat/message")) {
        return reponse({
          reponse: "Je te propose le 4x4 — palier 3.",
          action: {
            type: "choisir",
            seance_id: 1,
            blocage: null,
            texte_libre: null,
            gym_nom: null,
            voie: null,
            lieu: null,
            realisation: null,
            note: null,
          },
        });
      }
      if (chemin.endsWith("/api/v1/seance/choisir")) {
        return new Response(
          JSON.stringify({ detail: "Séance 1 inconnue ou non proposée." }),
          { status: 400, headers: { "Content-Type": "application/json" } }
        );
      }
      return reponse(PROPOSITION);
    }) as unknown as typeof fetch;

    renderHome();
    fireEvent.change(screen.getByLabelText("Message"), { target: { value: "choisis pour moi" } });
    fireEvent.click(screen.getByRole("button", { name: "Envoyer" }));

    const confirmer = await screen.findByRole("button", { name: /Confirmer — choisir/u });
    fireEvent.click(confirmer);

    // L'alerte est rendue sur l'écran principal (section chat inline), avec le détail de l'API.
    const alerte = await screen.findByRole("alert");
    expect(alerte.textContent).toContain("Séance 1 inconnue");
  });
});

describe("échec de confirmation d’une action chat (ticket #67)", () => {
  // Sur échec de l’écriture (400), le bouton ne doit PAS passer « Confirmée » :
  // l’alerte reste visible et l’action reste re-confirmable.
  const casEchec: Array<{
    type: string;
    action: Record<string, unknown>;
    chemin: string;
    detail: string;
  }> = [
    {
      type: "choisir",
      action: {
        type: "choisir",
        seance_id: 1,
        blocage: null,
        texte_libre: null,
        gym_nom: null,
        voie: null,
        lieu: null,
        realisation: null,
        note: null,
      },
      chemin: "/api/v1/seance/choisir",
      detail: "Séance 1 inconnue ou non proposée.",
    },
    {
      type: "blocage",
      action: {
        type: "blocage",
        seance_id: 1,
        blocage: "kilter_indisponible",
        texte_libre: null,
        gym_nom: null,
        voie: null,
        lieu: null,
        realisation: null,
        note: null,
      },
      chemin: "/api/v1/seance/adapter",
      detail: "Blocage non reconnu.",
    },
    {
      type: "proposer",
      action: {
        type: "proposer",
        seance_id: null,
        blocage: null,
        texte_libre: null,
        gym_nom: "Annot",
        voie: null,
        lieu: null,
        realisation: null,
        note: null,
      },
      chemin: "/api/v1/seance/proposer",
      detail: "Aucune salle enregistrée.",
    },
    {
      type: "croix",
      action: {
        type: "croix",
        seance_id: null,
        blocage: null,
        texte_libre: null,
        gym_nom: null,
        voie: "La Bleue",
        lieu: "BlocParty",
        realisation: "croix",
        note: "",
      },
      chemin: "/api/v1/ticklist",
      detail: "La croix n’a pas pu être enregistrée.",
    },
  ];

  for (const cas of casEchec) {
    test(`« ${cas.type} » en échec (400) : alerte visible ET bouton PAS « Confirmée »`, async () => {
      globalThis.fetch = mock(async (url: unknown, init?: RequestInit) => {
        appels.push({ url: String(url), init });
        const chemin = String(url);
        if (chemin.endsWith("/api/v1/chat/message")) {
          return reponse({ reponse: "Réponse du chatbot.", action: cas.action });
        }
        if (chemin.endsWith(cas.chemin)) {
          return new Response(JSON.stringify({ detail: cas.detail }), {
            status: 400,
            headers: { "Content-Type": "application/json" },
          });
        }
        return reponse(PROPOSITION);
      }) as unknown as typeof fetch;

      renderHome();
      fireEvent.click(await screen.findByRole("button", { name: "Discuter" }));
      fireEvent.change(screen.getByLabelText("Message"), { target: { value: "go" } });
      fireEvent.click(screen.getByRole("button", { name: "Envoyer" }));

      const confirmer = await screen.findByRole("button", { name: `Confirmer — ${cas.type}` });
      fireEvent.click(confirmer);

      const dialog = screen.getByRole("dialog", { name: "Chat" });
      const alerte = await within(dialog).findByRole("alert");
      expect(alerte.textContent).toContain(cas.detail);
      // Ticket #67 : l'échec ne doit pas marquer le message « confirmee ».
      expect(within(dialog).queryByRole("button", { name: `Confirmée — ${cas.type}` })).toBeNull();
      expect(
        within(dialog).getByRole("button", { name: `Confirmer — ${cas.type}` })
      ).toBeTruthy();
    });
  }
});

describe("états d’erreur de la home (ticket #34)", () => {
  test("un échec de POST /seance/choisir affiche une erreur visible (pas d’échec silencieux)", async () => {
    // Ticket #34 : try/catch + état d'erreur sur « choisir » — le détail de l'API doit être affiché.
    globalThis.fetch = mock(async (url: unknown, init?: RequestInit) => {
      appels.push({ url: String(url), init });
      const chemin = String(url);
      if (chemin.endsWith("/api/v1/seance/choisir")) {
        return new Response(
          JSON.stringify({ detail: "Séance 1 inconnue ou non proposée." }),
          { status: 400, headers: { "Content-Type": "application/json" } }
        );
      }
      return reponse(PROPOSITION);
    }) as unknown as typeof fetch;

    renderHome();
    fireEvent.click(await screen.findByRole("button", { name: "Choisir" }));
    fireEvent.click(await screen.findByText("4x4 — palier 3", { selector: "button" }));

    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(screen.getByRole("alert").textContent).toContain("Séance 1 inconnue");
    // Le badge « — choisie » n'est pas posé.
    expect(screen.queryByText(/— choisie/u)).toBeNull();
  });

  test("un échec de POST /seance/proposer (autre salle) affiche une erreur visible", async () => {
    // Ticket #34 : try/catch + état d'erreur sur « proposerDansLaSalle ».
    globalThis.fetch = mock(async (url: unknown, init?: RequestInit) => {
      appels.push({ url: String(url), init });
      const chemin = String(url);
      if (chemin.endsWith("/api/v1/seance/proposer")) {
        return new Response(
          JSON.stringify({ detail: "Aucune salle enregistrée." }),
          { status: 400, headers: { "Content-Type": "application/json" } }
        );
      }
      return reponse(PROPOSITION);
    }) as unknown as typeof fetch;

    renderHome();
    fireEvent.click(await screen.findByRole("button", { name: "Choisir" }));
    fireEvent.change(screen.getByLabelText(/Nom de la salle/u), { target: { value: "Annot" } });
    fireEvent.click(screen.getByText("Proposer dans cette salle"));

    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(screen.getByRole("alert").textContent).toContain("Aucune salle enregistrée");
  });
});

describe("vague 2 (#76) — intentions forme et salle du champ texte", () => {
  test("une action « forme » confirmée appelle POST /seance/adapter avec niveau_fatigue et affiche les adaptations sous la carte", async () => {
    // Contrat PRODUCT.md (intention 1) : la carte s'ajuste et montre ce qu'elle a changé.
    globalThis.fetch = mock(async (url: unknown, init?: RequestInit) => {
      appels.push({ url: String(url), init });
      const chemin = String(url);
      if (chemin.endsWith("/api/v1/chat/message")) {
        return reponse({
          reponse: "OK, on réduit le volume — tu es à 4/5.",
          action: {
            type: "forme",
            seance_id: 1,
            blocage: null,
            texte_libre: null,
            gym_nom: null,
            voie: null,
            lieu: null,
            realisation: null,
            note: null,
            niveau_fatigue: 4,
          },
        });
      }
      if (chemin.endsWith("/api/v1/seance/adapter")) return reponse(PROPOSITION_ADAPTATION);
      return reponse(PROPOSITION);
    }) as unknown as typeof fetch;

    renderHome();
    fireEvent.change(await screen.findByLabelText("Message"), {
      target: { value: "je suis crevé" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Envoyer" }));

    const confirmer = await screen.findByRole("button", { name: /Confirmer — forme/u });
    fireEvent.click(confirmer);

    await waitFor(() => {
      const appel = appels.find((a) => a.url.endsWith("/api/v1/seance/adapter"));
      expect(appel).toBeTruthy();
      expect(JSON.parse(String(appel?.init?.body))).toEqual({ seance_id: 1, niveau_fatigue: 4 });
    });
    // Effet visible sur la carte : le bloc d'ajustement est rendu sous la carte.
    expect(await screen.findByLabelText("Ajustement proposé sur la carte")).toBeTruthy();
    expect(screen.getByText(/une seule variable change/u)).toBeTruthy();
  });

  test("une action « proposer » vers une salle inconnue relaie les questions_salle dans le fil sans créer la salle", async () => {
    // Contrat PRODUCT.md (intention 2) : salle inconnue → 2-3 questions ciblées, profil construit après.
    globalThis.fetch = mock(async (url: unknown, init?: RequestInit) => {
      appels.push({ url: String(url), init });
      const chemin = String(url);
      if (chemin.endsWith("/api/v1/chat/message")) {
        return reponse({
          reponse: "Je te prépare une séance à Annot.",
          action: {
            type: "proposer",
            seance_id: null,
            blocage: null,
            texte_libre: null,
            gym_nom: "Annot",
            voie: null,
            lieu: null,
            realisation: null,
            note: null,
            niveau_fatigue: null,
          },
        });
      }
      if (chemin.endsWith("/api/v1/seance/proposer")) {
        return reponse({ ...PROPOSITION, gym_nom: "Annot", options: [], questions_salle: [
          "Fréquentation de la salle en ce moment : calme, modérée ou pleine ?",
          "Le Kilter (ou le panneau motorisé) est-il disponible ?",
          "Des sections sont-elles fermées aujourd'hui ?",
        ] });
      }
      return reponse(PROPOSITION);
    }) as unknown as typeof fetch;

    renderHome();
    fireEvent.change(await screen.findByLabelText("Message"), {
      target: { value: "je vais à Annot ce soir" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Envoyer" }));

    const confirmer = await screen.findByRole("button", { name: /Confirmer — proposer/u });
    fireEvent.click(confirmer);

    // Les 3 questions sont relayées dans le transcript (couche texte) sans création de salle.
    expect(await screen.findByText(/Salle « Annot » inconnue — 3 questions/u)).toBeTruthy();
    const appel = appels.find((a) => a.url.endsWith("/api/v1/seance/proposer"));
    expect(JSON.parse(String(appel?.init?.body))).toEqual({ gym_nom: "Annot" });
  });
});

describe("vague 3 (#78) — intentions 3 et 4 du champ texte", () => {
  test("une action « seance_realisee » montre le résumé structuré puis n’écrit qu’après confirmation par tap", async () => {
    // Contrat PRODUCT.md (intention 3) : séance structurée montrée pour validation avant enregistrement.
    globalThis.fetch = mock(async (url: unknown, init?: RequestInit) => {
      appels.push({ url: String(url), init });
      const chemin = String(url);
      if (chemin.endsWith("/api/v1/chat/message")) {
        return reponse({
          reponse: "Séance du 2026-12-04 à Bréa : 1 chute, pompe max 7/10, 50 min.",
          action: {
            type: "seance_realisee",
            seance_id: null,
            blocage: null,
            texte_libre: "4x4 palier 3, 1 chute en série 2",
            gym_nom: "Bréa",
            voie: null,
            lieu: null,
            realisation: null,
            note: null,
            niveau_fatigue: null,
            date: "2026-12-04",
            chutes: 1,
            pompe_max: 7,
            duree_minutes: 50,
          },
        });
      }
      if (chemin.endsWith("/api/v1/seance/realisee")) {
        return reponse({ seance_id: 99, statut: "realisee", gym_nom: "Bréa", date: "2026-12-04" });
      }
      return reponse(PROPOSITION);
    }) as unknown as typeof fetch;

    renderHome();
    fireEvent.change(await screen.findByLabelText("Message"), {
      target: { value: "j'ai fait une séance à Bréa hier" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Envoyer" }));

    // Résumé structuré visible dans le fil AVANT toute écriture.
    expect(await screen.findByText(/2026-12-04 · Bréa · 1 chute\(s\) · pompe max 7\/10 · 50 min/u)).toBeTruthy();
    const confirmer = screen.getByRole("button", { name: /Confirmer — seance_realisee/u });
    expect(appels.find((a) => a.url.endsWith("/api/v1/seance/realisee"))).toBeUndefined();

    fireEvent.click(confirmer);

    await waitFor(() => {
      const appel = appels.find((a) => a.url.endsWith("/api/v1/seance/realisee"));
      expect(appel).toBeTruthy();
      const body = JSON.parse(String(appel?.init?.body));
      expect(body.gym_nom).toBe("Bréa");
      expect(body.chutes).toBe(1);
      expect(body.pompe_par_serie).toEqual([7]);
    });
    expect(await screen.findByText(/Confirmée — seance_realisee/u)).toBeTruthy();
  });

  test("une action « cr » confirmée passe par POST /seance/adapter en texte libre (règles du protocole)", async () => {
    // Contrat PRODUCT.md (intention 4) : CR en cours → ajustement en direct, une seule variable.
    globalThis.fetch = mock(async (url: unknown, init?: RequestInit) => {
      appels.push({ url: String(url), init });
      const chemin = String(url);
      if (chemin.endsWith("/api/v1/chat/message")) {
        return reponse({
          reponse: "Chute en série 2 : je te propose de finir plus tôt.",
          action: {
            type: "cr",
            seance_id: 1,
            blocage: null,
            texte_libre: "chute en série 2, pompe à 8",
            gym_nom: null,
            voie: null,
            lieu: null,
            realisation: null,
            note: null,
            niveau_fatigue: null,
            date: null,
            chutes: null,
            pompe_max: null,
            duree_minutes: null,
          },
        });
      }
      if (chemin.endsWith("/api/v1/seance/adapter")) return reponse(PROPOSITION_ADAPTATION);
      return reponse(PROPOSITION);
    }) as unknown as typeof fetch;

    renderHome();
    fireEvent.change(await screen.findByLabelText("Message"), {
      target: { value: "CR : chute en série 2, pompe à 8" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Envoyer" }));

    const confirmer = await screen.findByRole("button", { name: /Confirmer — cr/u });
    fireEvent.click(confirmer);

    await waitFor(() => {
      const appel = appels.find((a) => a.url.endsWith("/api/v1/seance/adapter"));
      expect(appel).toBeTruthy();
      expect(JSON.parse(String(appel?.init?.body))).toEqual({
        seance_id: 1,
        texte_libre: "chute en série 2, pompe à 8",
      });
    });
    // Effet visible sur la carte.
    expect(await screen.findByLabelText("Ajustement proposé sur la carte")).toBeTruthy();
  });
});

describe("vague 5 (#82) — audit UX : états d'erreur avec réessai", () => {
  test("un échec de chargement de la home affiche une alerte + un bouton « Réessayer » qui relance le GET", async () => {
    // Audit #60 : état d'erreur explicite avec réessai, pas un « Chargement… » figé.
    let echecs = 0;
    globalThis.fetch = mock(async (url: unknown, init?: RequestInit) => {
      appels.push({ url: String(url), init });
      if (String(url).endsWith("/api/v1/seance/du-jour")) {
        echecs += 1;
        if (echecs === 1) {
          return new Response(JSON.stringify({ detail: "boom" }), {
            status: 500,
            headers: { "Content-Type": "application/json" },
          });
        }
        return reponse(PROPOSITION);
      }
      return reponse(PROPOSITION);
    }) as unknown as typeof fetch;

    renderHome();

    expect(await screen.findByRole("alert")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Réessayer" }));

    // La carte revient après le réessai.
    expect(await screen.findByText("Prochaine séance")).toBeTruthy();
    expect(appels.filter((a) => a.url.endsWith("/api/v1/seance/du-jour")).length).toBe(2);
  });
});
