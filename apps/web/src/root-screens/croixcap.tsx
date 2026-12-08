import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import type { ActionEnAttente } from "../chat";
import { envoyerMessageChat } from "../chat";
import { saisirCroix } from "../api/ticklist";
import { aujourdhui } from "../carnet-de-croix";
import type { RootScreens, RootTexts, StarterScreenProps } from "../root-screens";
import type { ContexteSalle, PropositionAdaptation } from "../seance-du-jour";
import {
  choisirAdaptation,
  choisirSeance,
  fetchAdaptations,
  fetchSeanceDuJour,
  proposerSeance,
} from "../seance-du-jour";

/**
 * La contribution CroixCap des écrans racine : l'app est en français (`lang="fr"`) et sa page
 * d'accueil est glanceable — carte « Séance du jour » + badge d'état du cycle visibles sans ouvrir
 * le chat, qui s'ouvre en bottom-sheet non modale au-dessus de la home.
 */

const FR: RootTexts = {
  lang: "fr",
  dir: "ltr",
  missingChunkTitle: "L’application a été mise à jour",
  missingChunk:
    "Cette page n’a pas pu se charger, probablement parce que l’application a été mise à jour. Rechargez pour obtenir la dernière version.",
  reload: "Recharger",
  errorTitle: "Une erreur est survenue",
  errorDescription:
    "Cette page a rencontré un problème inattendu. Réessayez, ou revenez dans un moment.",
  retry: "Réessayer",
  errorDetails: "Détails",
  notFound: "Page introuvable",
  notFoundDescription: "Rien ne se trouve à cette adresse.",
  home: "Aller à l’accueil",
  starterEyebrow: "CroixCap",
  starterHint: () => <>Bienvenue dans CroixCap.</>,
};

/** Formate une durée en minutes lisible d’un coup d’œil : « 36 h 00 » ou « 45 min ». */
const formatDuree = (minutes: number): string => {
  if (minutes >= 60) {
    const [h, m] = [Math.floor(minutes / 60), minutes % 60];
    return `${h} h ${String(m).padStart(2, "0")}`;
  }
  return `${minutes} min`;
};

/** Chips de blocage canoniques, affichées en français (contextuelles à la salle du jour). */
const ETIQUETTES_BLOCAGE: Record<string, string> = {
  kilter_indisponible: "Kilter indisponible",
  foule: "Salle pleine",
  section_fermee: "Section fermée",
  fatigue: "Fatigue",
  meteo: "Météo",
};

// Cibles tactiles ≥ 44 pt, contraste ≥ 4.5:1 (texte clair sur fond sombre, dark mode par défaut).
const bouton =
  "min-h-[44px] min-w-[44px] rounded-xl bg-emerald-400 px-4 py-3 font-semibold text-neutral-950";
const boutonSecondaire =
  "min-h-[44px] min-w-[44px] rounded-xl border border-neutral-700 bg-neutral-900 px-4 py-3 font-semibold text-neutral-100";

/** Un message du chat : celui de Paul ou la réponse du chatbot (+ action en attente). */
interface MessageChatUI {
  role: "moi" | "chat";
  texte: string;
  action: ActionEnAttente | null;
  confirmee?: boolean;
}

/** La home glanceable de CroixCap : badge d’état du cycle + carte « Séance du jour » + chat. */
export const Home = () => {
  const queryClient = useQueryClient();
  const { data, isPending, isError } = useQuery({
    queryKey: ["seance-du-jour"],
    queryFn: () => fetchSeanceDuJour(),
  });
  const [chatOuvert, setChatOuvert] = useState(false);
  const [choix, setChoix] = useState<number | null>(null);
  const [nomSalle, setNomSalle] = useState("");
  const [kilterDispo, setKilterDispo] = useState(true);
  const [frequentation, setFrequentation] = useState("calme");
  const [blocageOuvert, setBlocageOuvert] = useState(false);
  const [texteBlocage, setTexteBlocage] = useState("");
  const [propositionBlocage, setPropositionBlocage] =
    useState<PropositionAdaptation | null>(null);
  const [adaptationChoisie, setAdaptationChoisie] = useState("");
  const [erreur, setErreur] = useState("");
  const [enCours, setEnCours] = useState(false);
  const [discuterOuvert, setDiscuterOuvert] = useState(false);
  const [messages, setMessages] = useState<MessageChatUI[]>([]);
  const [brouillon, setBrouillon] = useState("");
  const [chatEnCours, setChatEnCours] = useState(false);

  const envoyerMessage = async () => {
    const message = brouillon.trim();
    if (!message || chatEnCours) return;
    setBrouillon("");
    setChatEnCours(true);
    setMessages((m) => [...m, { role: "moi", texte: message, action: null }]);
    try {
      const res = await envoyerMessageChat(message);
      setMessages((m) => [...m, { role: "chat", texte: res.reponse, action: res.action }]);
    } catch (e) {
      setMessages((m) => [
        ...m,
        {
          role: "chat",
          texte: e instanceof Error ? e.message : "Le chat a échoué.",
          action: null,
        },
      ]);
    } finally {
      setChatEnCours(false);
    }
  };

  // Confirmation par tap : seule l'écriture passe par les endpoints de séance existants.
  const confirmerAction = async (action: ActionEnAttente) => {
    setChatEnCours(true);
    setErreur("");
    try {
      if (action.type === "choisir" && action.seance_id != null) {
        await choisir(action.seance_id);
      } else if (action.type === "blocage") {
        await declarerBlocage(action.blocage ?? undefined, action.texte_libre ?? undefined);
      } else if (action.type === "proposer") {
        await proposerSeance(action.gym_nom ? { gym_nom: action.gym_nom } : {});
        await queryClient.invalidateQueries({ queryKey: ["seance-du-jour"] });
      } else if (action.type === "croix" && action.voie && action.lieu) {
        // « Saisir une croix » : l'écriture passe par POST /api/v1/ticklist, à la date du jour.
        await saisirCroix({
          voie: action.voie,
          lieu: action.lieu,
          date: aujourdhui(),
          realisation: action.realisation === "flash" ? "flash" : "croix",
          note: action.note ?? "",
        });
      }
      setMessages((m) =>
        m.map((msg) => (msg.action === action ? { ...msg, confirmee: true } : msg))
      );
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Échec de la confirmation.");
    } finally {
      setChatEnCours(false);
    }
  };

  const declarerBlocage = async (blocage?: string, texteLibre?: string) => {
    const seanceId = choix ?? data?.options[0]?.seance_id;
    if (!seanceId) throw new Error("Aucune séance du jour à adapter.");
    setEnCours(true);
    setErreur("");
    try {
      const proposition = await fetchAdaptations({
        seance_id: seanceId,
        blocage,
        texte_libre: texteLibre,
      });
      setPropositionBlocage(proposition);
      setAdaptationChoisie("");
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Échec de la déclaration du blocage.");
      // Propage : confirmerAction ne doit marquer « confirmee » que si l'appel réussit (ticket #67).
      throw e;
    } finally {
      setEnCours(false);
    }
  };

  const choisirAdaptationChoix = async (index: number) => {
    const seanceId = propositionBlocage?.seance_id;
    if (!seanceId) return;
    setErreur("");
    try {
      const res = await choisirAdaptation(seanceId, index);
      setAdaptationChoisie(res.adaptation_choisie);
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Échec de l'enregistrement de l'adaptation.");
    }
  };

  const choisir = async (seanceId: number) => {
    setEnCours(true);
    setErreur("");
    try {
      await choisirSeance(seanceId);
      setChoix(seanceId);
      await queryClient.invalidateQueries({ queryKey: ["seance-du-jour"] });
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Échec de l'enregistrement du choix.");
      // Propage : confirmerAction ne doit marquer « confirmee » que si l'appel réussit (ticket #67).
      throw e;
    } finally {
      setEnCours(false);
    }
  };

  const proposerDansLaSalle = async () => {
    const contexte: ContexteSalle = {
      gym_nom: nomSalle,
      etat_du_jour: {
        frequentation,
        sections_fermees: [],
        kilter_disponible: kilterDispo,
      },
    };
    setEnCours(true);
    setErreur("");
    try {
      await proposerSeance(contexte);
      setNomSalle("");
      await queryClient.invalidateQueries({ queryKey: ["seance-du-jour"] });
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Échec de la proposition dans cette salle.");
    } finally {
      setEnCours(false);
    }
  };

  const proposer = async () => {
    setEnCours(true);
    setErreur("");
    try {
      await proposerSeance();
      await queryClient.invalidateQueries({ queryKey: ["seance-du-jour"] });
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Échec de la proposition du jour.");
    } finally {
      setEnCours(false);
    }
  };

  return (
    <main className="mx-auto flex min-h-full max-w-2xl flex-col gap-4 bg-neutral-950 p-4 text-neutral-100">
      <header className="flex items-center justify-between gap-2">
        <h1 className="text-2xl font-semibold">CroixCap</h1>
        <a href="/cycle" className={boutonSecondaire}>
          Cycle & profil
        </a>
        <a href="/carnet-de-croix" className={boutonSecondaire}>
          Carnet de croix
        </a>
        {data && (
          <p
            aria-label="État du cycle"
            className="rounded-full border border-neutral-700 bg-neutral-900 px-3 py-2 text-sm"
          >
            Palier {data.palier_actuel}
            {data.recuperation_restante_minutes > 0
              ? ` · récup restante ${formatDuree(data.recuperation_restante_minutes)}`
              : " · récup OK"}
            {data.repos_allonge ? " · repos allongé" : ""}
          </p>
        )}
      </header>

      <section
        aria-label="Séance du jour"
        className="rounded-2xl border border-neutral-800 bg-neutral-900 p-4"
      >
        <h2 className="text-lg font-semibold">Séance du jour</h2>
        {data && (
          <p className="mt-1 text-sm text-neutral-400">
            {data.gym_nom} · palier proposé {data.palier_propose}
          </p>
        )}
        {isPending && <p className="mt-2 text-sm text-neutral-400">Chargement…</p>}
        {isError && (
          <p className="mt-2 text-sm text-neutral-400">
            Impossible de charger la proposition.
          </p>
        )}
        {data && data.options.length === 0 && !isPending && (
          <button
            type="button"
            className={`${bouton} mt-3`}
            disabled={enCours}
            onClick={() => proposer()}
          >
            Proposer la séance du jour
          </button>
        )}
        <ul className="mt-3 flex flex-col gap-2">
          {data?.options.map((option) => (
            <li
              key={option.seance_id}
              className="rounded-xl border border-neutral-800 bg-neutral-950 p-3"
            >
              <p className="font-semibold">{option.titre}</p>
              <p className="text-sm text-neutral-400">{option.description}</p>
              <p className="text-sm text-neutral-400">
                {option.exercices.join(" · ")}
                {option.duree_minutes > 0 ? ` · ${formatDuree(option.duree_minutes)}` : ""}
              </p>
            </li>
          ))}
        </ul>
      </section>

      <div className="flex gap-2">
        <button type="button" className={bouton} onClick={() => setChatOuvert(true)}>
          Choisir
        </button>
        <button
          type="button"
          className={boutonSecondaire}
          aria-expanded={discuterOuvert}
          onClick={() => setDiscuterOuvert(true)}
        >
          Discuter
        </button>
      </div>

      {discuterOuvert && (
        <div
          role="dialog"
          aria-modal="false"
          aria-label="Chat"
          className="fixed inset-x-0 bottom-0 z-10 rounded-t-2xl border border-neutral-800 bg-neutral-900 p-4 md:inset-x-auto md:inset-y-0 md:right-0 md:h-full md:w-96 md:rounded-l-2xl md:rounded-tr-none"
        >
          <div className="mx-auto flex max-w-2xl flex-col gap-3">
            <h2 className="text-lg font-semibold">Discuter avec CroixCap</h2>
            <ul className="flex flex-col gap-2" aria-label="Messages du chat">
              {messages.map((message, index) => (
                <li
                  key={index}
                  className={
                    message.role === "moi"
                      ? "self-end rounded-xl bg-emerald-400 px-3 py-2 text-neutral-950"
                      : "self-start rounded-xl bg-neutral-950 px-3 py-2 text-neutral-100"
                  }
                >
                  <p className="text-sm">{message.texte}</p>
                  {message.action && (
                    <button
                      type="button"
                      className={boutonSecondaire + " mt-2"}
                      disabled={chatEnCours || message.confirmee}
                      onClick={() => confirmerAction(message.action!)}
                    >
                      {message.confirmee
                        ? `Confirmée — ${message.action.type}`
                        : `Confirmer — ${message.action.type}`}
                    </button>
                  )}
                </li>
              ))}
            </ul>
            {erreur && (
              <p role="alert" className="text-sm text-red-400">
                {erreur}
              </p>
            )}
            <label className="flex flex-col gap-1 text-sm">
              Message
              <input
                className="min-h-[44px] rounded-lg border border-neutral-700 bg-neutral-950 px-3"
                value={brouillon}
                onChange={(e) => setBrouillon(e.target.value)}
              />
            </label>
            <button
              type="button"
              className={bouton}
              disabled={brouillon.trim() === "" || chatEnCours}
              onClick={() => void envoyerMessage()}
            >
              Envoyer
            </button>
            <button
              type="button"
              className={boutonSecondaire}
              onClick={() => setDiscuterOuvert(false)}
            >
              Fermer
            </button>
          </div>
        </div>
      )}

      {chatOuvert && (
        <div
          role="dialog"
          aria-modal="false"
          aria-label="Choisir la séance"
          // Mobile : bottom-sheet ; desktop (md+) : panneau latéral fixe à droite (ADR 0002).
          className="fixed inset-x-0 bottom-0 z-10 rounded-t-2xl border border-neutral-800 bg-neutral-900 p-4 md:inset-x-auto md:inset-y-0 md:right-0 md:h-full md:w-96 md:rounded-l-2xl md:rounded-tr-none"
        >
          <div className="mx-auto flex max-w-2xl flex-col gap-3">
            <h2 className="text-lg font-semibold">Choisir la séance</h2>
            <ul className="flex flex-col gap-2">
              {data?.options.map((option) => (
                <li key={option.seance_id}>
                  <button
                    type="button"
                    className={boutonSecondaire}
                    aria-pressed={choix === option.seance_id || option.statut === "choisie"}
                    disabled={enCours}
                    // L'erreur est déjà affichée par le wrapper ; on avale ici la rejection propagée.
                    onClick={() => void choisir(option.seance_id).catch(() => {})}
                  >
                    {option.titre}
                    {choix === option.seance_id || option.statut === "choisie" ? " — choisie" : ""}
                  </button>
                </li>
              ))}
            </ul>
            {erreur && (
              <p role="alert" className="text-sm text-red-400">
                {erreur}
              </p>
            )}
            <fieldset className="flex flex-col gap-2 rounded-xl border border-neutral-800 p-3">
              <legend className="px-1 text-sm font-semibold">
                Séance dans une autre salle
              </legend>
              <label className="flex flex-col gap-1 text-sm">
                Nom de la salle
                <input
                  className="min-h-[44px] rounded-lg border border-neutral-700 bg-neutral-950 px-3"
                  value={nomSalle}
                  onChange={(e) => setNomSalle(e.target.value)}
                />
              </label>
              <label className="flex min-h-[44px] items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  className="h-5 w-5"
                  checked={kilterDispo}
                  onChange={(e) => setKilterDispo(e.target.checked)}
                />
                Kilter disponible
              </label>
              <label className="flex flex-col gap-1 text-sm">
                Fréquentation
                <select
                  className="min-h-[44px] rounded-lg border border-neutral-700 bg-neutral-950 px-3"
                  value={frequentation}
                  onChange={(e) => setFrequentation(e.target.value)}
                >
                  <option value="calme">Calme</option>
                  <option value="moderee">Modérée</option>
                  <option value="pleine">Pleine</option>
                </select>
              </label>
              <button
                type="button"
                className={bouton}
                disabled={nomSalle.trim() === "" || enCours}
                onClick={() => proposerDansLaSalle()}
              >
                Proposer dans cette salle
              </button>
            </fieldset>
            <button
              type="button"
              className={boutonSecondaire}
              aria-expanded={blocageOuvert}
              onClick={() => setBlocageOuvert((v) => !v)}
            >
              Quelque chose bloque
            </button>
            {blocageOuvert && (
              <fieldset className="flex flex-col gap-2 rounded-xl border border-neutral-800 p-3">
                <legend className="px-1 text-sm font-semibold">
                  Déclarer un blocage
                </legend>
                <div className="flex flex-wrap gap-2">
                  {data?.blocages_suggeres.map((blocage) => (
                    <button
                      key={blocage}
                      type="button"
                      className={boutonSecondaire}
                      disabled={enCours}
                      // L'erreur est déjà affichée par le wrapper ; on avale ici la rejection propagée.
                      onClick={() => void declarerBlocage(blocage).catch(() => {})}
                    >
                      {ETIQUETTES_BLOCAGE[blocage] ?? blocage}
                    </button>
                  ))}
                </div>
                <label className="flex flex-col gap-1 text-sm">
                  Ou en texte libre
                  <input
                    className="min-h-[44px] rounded-lg border border-neutral-700 bg-neutral-950 px-3"
                    value={texteBlocage}
                    onChange={(e) => setTexteBlocage(e.target.value)}
                  />
                </label>
                <button
                  type="button"
                  className={bouton}
                  disabled={texteBlocage.trim() === "" || enCours}
                  // L'erreur est déjà affichée par le wrapper ; on avale ici la rejection propagée.
                  onClick={() => void declarerBlocage(undefined, texteBlocage).catch(() => {})}
                >
                  Déclarer
                </button>
                {propositionBlocage && (
                  <ul className="flex flex-col gap-2" aria-label="Adaptations proposées">
                    {propositionBlocage.adaptations.map((adaptation, index) => (
                      <li key={adaptation.titre}>
                        <button
                          type="button"
                          className={boutonSecondaire}
                          aria-pressed={adaptationChoisie === adaptation.titre}
                          onClick={() => choisirAdaptationChoix(index)}
                        >
                          {adaptation.titre}
                          {adaptationChoisie === adaptation.titre ? " — choisie" : ""}
                        </button>
                        <p className="mt-1 text-sm text-neutral-400">
                          {adaptation.description}
                        </p>
                      </li>
                    ))}
                  </ul>
                )}
              </fieldset>
            )}
            <button
              type="button"
              className={boutonSecondaire}
              onClick={() => setChatOuvert(false)}
            >
              Fermer
            </button>
          </div>
        </div>
      )}
    </main>
  );
};

const CroixCapScreens: RootScreens = {
  resolveLocale: () => "fr",
  texts: () => FR,
  Starter: (_props: StarterScreenProps) => <Home />,
};

export default CroixCapScreens;
