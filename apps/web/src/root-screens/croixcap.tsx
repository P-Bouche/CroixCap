import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import type { RootScreens, RootTexts, StarterScreenProps } from "../root-screens";
import type { Adaptation, ContexteSalle } from "../seance-du-jour";
import {
  adapterSeance,
  choisirAdaptation,
  choisirSeance,
  fetchBlocages,
  fetchSeanceDuJour,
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

// Cibles tactiles ≥ 44 pt, contraste ≥ 4.5:1 (texte clair sur fond sombre, dark mode par défaut).
const bouton =
  "min-h-[44px] min-w-[44px] rounded-xl bg-emerald-400 px-4 py-3 font-semibold text-neutral-950";
const boutonSecondaire =
  "min-h-[44px] min-w-[44px] rounded-xl border border-neutral-700 bg-neutral-900 px-4 py-3 font-semibold text-neutral-100";
const chip =
  "min-h-[44px] rounded-full border border-neutral-700 bg-neutral-900 px-4 py-3 text-sm font-semibold text-neutral-100";

/** Libellés français des blocages canoniques (les chips du raccourci 2 taps). */
const LIBELLES_BLOCAGES: Record<string, string> = {
  kilter: "Kilter indisponible",
  foule: "Salle pleine",
  section_fermee: "Section fermée",
  fatigue: "Fatigue",
  meteo: "Météo",
};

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
  const [adaptation, setAdaptation] = useState<Adaptation | null>(null);
  const [adaptationChoisie, setAdaptationChoisie] = useState("");

  // Chips de blocage contextuels à la salle du jour (équipement déclaré dans le Gym).
  const gymNom = data?.gym_nom;
  const { data: chips } = useQuery({
    queryKey: ["blocages", gymNom],
    queryFn: () => fetchBlocages(gymNom ?? ""),
    enabled: chatOuvert && blocageOuvert && Boolean(gymNom),
  });

  const seanceDuJour = choix ?? data?.options[0]?.seance_id ?? null;

  const choisir = async (seanceId: number) => {
    await choisirSeance(seanceId);
    setChoix(seanceId);
    await queryClient.invalidateQueries({ queryKey: ["seance-du-jour"] });
  };

  const declarerBlocage = async (blocage: string) => {
    if (seanceDuJour === null) return;
    if (choix === null) {
      // Adapter, c'est déjà choisir : les autres propositions du jour sont écartées.
      await choisirSeance(seanceDuJour);
      setChoix(seanceDuJour);
    }
    setAdaptation(await adapterSeance(seanceDuJour, blocage));
  };

  const choisirUneAdaptation = async (titre: string) => {
    if (seanceDuJour === null) return;
    await choisirAdaptation(seanceDuJour, titre);
    setAdaptationChoisie(titre);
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
    const proposition = await fetchSeanceDuJour(contexte);
    queryClient.setQueryData(["seance-du-jour"], proposition);
    setNomSalle("");
  };

  return (
    <main className="mx-auto flex min-h-full max-w-2xl flex-col gap-4 bg-neutral-950 p-4 text-neutral-100">
      <header className="flex items-center justify-between gap-2">
        <h1 className="text-2xl font-semibold">CroixCap</h1>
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

      <button type="button" className={bouton} onClick={() => setChatOuvert(true)}>
        Discuter / choisir
      </button>

      {chatOuvert && (
        <div
          role="dialog"
          aria-modal="false"
          aria-label="Chat"
          className="fixed inset-x-0 bottom-0 z-10 rounded-t-2xl border border-neutral-800 bg-neutral-900 p-4"
        >
          <div className="mx-auto flex max-w-2xl flex-col gap-3">
            <h2 className="text-lg font-semibold">Choisir la séance</h2>
            <ul className="flex flex-col gap-2">
              {data?.options.map((option) => (
                <li key={option.seance_id}>
                  <button
                    type="button"
                    className={boutonSecondaire}
                    aria-pressed={choix === option.seance_id}
                    onClick={() => choisir(option.seance_id)}
                  >
                    {option.titre}
                    {choix === option.seance_id ? " — choisie" : ""}
                  </button>
                </li>
              ))}
            </ul>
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
                disabled={nomSalle.trim() === ""}
                onClick={() => proposerDansLaSalle()}
              >
                Proposer dans cette salle
              </button>
            </fieldset>
            <button
              type="button"
              className={boutonSecondaire}
              onClick={() => setBlocageOuvert(true)}
            >
              Quelque chose bloque
            </button>
            {blocageOuvert && (
              <fieldset className="flex flex-col gap-2 rounded-xl border border-neutral-800 p-3">
                <legend className="px-1 text-sm font-semibold">
                  Déclarer un blocage
                </legend>
                <ul className="flex flex-wrap gap-2">
                  {(chips?.blocages ?? []).map((blocage) => (
                    <li key={blocage}>
                      <button
                        type="button"
                        className={chip}
                        onClick={() => declarerBlocage(blocage)}
                      >
                        {LIBELLES_BLOCAGES[blocage] ?? blocage}
                      </button>
                    </li>
                  ))}
                </ul>
                <label className="flex flex-col gap-1 text-sm">
                  Déclare ce qui bloque (texte libre)
                  <input
                    className="min-h-[44px] rounded-lg border border-neutral-700 bg-neutral-950 px-3"
                    value={texteBlocage}
                    onChange={(e) => setTexteBlocage(e.target.value)}
                  />
                </label>
                <button
                  type="button"
                  className={bouton}
                  disabled={texteBlocage.trim() === ""}
                  onClick={() => declarerBlocage(texteBlocage.trim())}
                >
                  Déclarer le blocage
                </button>
              </fieldset>
            )}
            {adaptation && (
              <section aria-label="Adaptations proposées" className="flex flex-col gap-2">
                <h3 className="text-sm font-semibold">
                  Adaptations — une seule variable change
                </h3>
                <ul className="flex flex-col gap-2">
                  {adaptation.options.map((option) => (
                    <li key={option.titre}>
                      <button
                        type="button"
                        className={boutonSecondaire}
                        aria-pressed={adaptationChoisie === option.titre}
                        onClick={() => choisirUneAdaptation(option.titre)}
                      >
                        {option.titre}
                        {adaptationChoisie === option.titre
                          ? " — adaptation enregistrée"
                          : ""}
                      </button>
                    </li>
                  ))}
                </ul>
              </section>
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
