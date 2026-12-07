import { useEffect, useState } from "react";
import type { FormEvent } from "react";

import { listerTicklist, saisirCroix } from "./api/ticklist";
import type { EntreeTicklist, Realisation } from "./api/ticklist";
import { exporter8anu, importerOblyk } from "./api/sync";

/** La date du jour en YYYY-MM-DD (fuseau local), pour la saisie d'une croix. */
export const aujourdhui = (): string => {
  const maintenant = new Date();
  const iso = new Date(maintenant.getTime() - maintenant.getTimezoneOffset() * 60_000)
    .toISOString()
    .slice(0, 10);
  return iso;
};

const formatDate = (iso: string): string =>
  new Date(`${iso}T00:00:00`).toLocaleDateString("fr-FR", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });

const badgeRealisation = (realisation: Realisation): string =>
  realisation === "croix"
    ? "bg-emerald-700 text-white"
    : "bg-sky-700 text-white";

/** Une ligne du carnet : date, voie, lieu, badge croix/flash, note — lisible d’un coup d’œil. */
const LigneTicklist = ({ entree }: { entree: EntreeTicklist }) => (
  <li className="flex items-center gap-3 border-b border-zinc-200 px-4 py-3 last:border-b-0 dark:border-zinc-800">
    <span className="w-24 shrink-0 text-sm text-zinc-500 dark:text-zinc-400">
      {formatDate(entree.date)}
    </span>
    <span className="min-w-0 flex-1">
      <span className="block truncate font-medium text-zinc-900 dark:text-zinc-100">
        {entree.voie}
      </span>
      <span className="block truncate text-sm text-zinc-500 dark:text-zinc-400">
        {entree.lieu}
        {entree.note ? ` — ${entree.note}` : ""}
      </span>
    </span>
    <span
      className={`rounded-full px-2.5 py-1 text-xs font-semibold ${badgeRealisation(entree.realisation)}`}
    >
      {entree.realisation === "croix" ? "Croix" : "Flash"}
    </span>
  </li>
);

/** Le chat en bottom-sheet : la saisie d’une croix ou d’un flash (voie, lieu, date, note). */
const ChatSaisie = ({
  onEnregistre,
  onFerme,
}: {
  onEnregistre: (entree: EntreeTicklist) => void;
  onFerme: () => void;
}) => {
  const [voie, setVoie] = useState("");
  const [lieu, setLieu] = useState("");
  const [date, setDate] = useState(aujourdhui());
  const [realisation, setRealisation] = useState<Realisation>("croix");
  const [note, setNote] = useState("");
  const [erreur, setErreur] = useState("");
  const [enCours, setEnCours] = useState(false);

  const soumettre = async (event: FormEvent) => {
    event.preventDefault();
    setEnCours(true);
    setErreur("");
    try {
      const entree = await saisirCroix({ voie, lieu, date, realisation, note });
      onEnregistre(entree);
      onFerme();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "La croix n’a pas pu être enregistrée.");
    } finally {
      setEnCours(false);
    }
  };

  const champ =
    "w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-zinc-900 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100";
  const label = "block text-sm font-medium text-zinc-700 dark:text-zinc-300";

  return (
    <div className="fixed inset-x-0 bottom-0 z-10 border-t border-zinc-200 bg-white p-4 shadow-lg dark:border-zinc-800 dark:bg-zinc-950">
      <form onSubmit={soumettre} className="mx-auto flex max-w-2xl flex-col gap-3">
        <p className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
          Nouvelle croix ou flash
        </p>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label htmlFor="ticklist-voie" className={label}>
              Voie
            </label>
            <input
              id="ticklist-voie"
              className={champ}
              value={voie}
              onChange={(e) => setVoie(e.target.value)}
              required
            />
          </div>
          <div>
            <label htmlFor="ticklist-lieu" className={label}>
              Lieu
            </label>
            <input
              id="ticklist-lieu"
              className={champ}
              value={lieu}
              onChange={(e) => setLieu(e.target.value)}
              required
            />
          </div>
          <div>
            <label htmlFor="ticklist-date" className={label}>
              Date
            </label>
            <input
              id="ticklist-date"
              type="date"
              className={champ}
              value={date}
              onChange={(e) => setDate(e.target.value)}
              required
            />
          </div>
          <div>
            <span className={label}>Réalisation</span>
            <div className="flex gap-2" role="group" aria-label="Réalisation">
              {(["croix", "flash"] as const).map((r) => (
                <button
                  key={r}
                  type="button"
                  aria-pressed={realisation === r}
                  onClick={() => setRealisation(r)}
                  className={`min-h-11 flex-1 rounded-lg px-3 font-medium ${
                    realisation === r
                      ? badgeRealisation(r)
                      : "border border-zinc-300 text-zinc-700 dark:border-zinc-700 dark:text-zinc-300"
                  }`}
                >
                  {r === "croix" ? "Croix" : "Flash"}
                </button>
              ))}
            </div>
          </div>
        </div>
        <div>
          <label htmlFor="ticklist-note" className={label}>
            Note
          </label>
          <input
            id="ticklist-note"
            className={champ}
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
        </div>
        {erreur ? (
          <p role="alert" className="text-sm text-red-700 dark:text-red-400">
            {erreur}
          </p>
        ) : null}
        <div className="flex gap-2">
          <button
            type="submit"
            disabled={enCours}
            className="min-h-11 flex-1 rounded-lg bg-zinc-900 font-semibold text-white disabled:opacity-50 dark:bg-zinc-100 dark:text-zinc-900"
          >
            Enregistrer
          </button>
          <button
            type="button"
            onClick={onFerme}
            className="min-h-11 rounded-lg border border-zinc-300 px-4 text-zinc-700 dark:border-zinc-700 dark:text-zinc-300"
          >
            Annuler
          </button>
        </div>
      </form>
    </div>
  );
};

/** Le carnet de croix, glanceable depuis la home : la liste, le chat de saisie, la synchro Oblyk et l’export 8a.nu. */
export const CarnetDeCroix = () => {
  const [entrees, setEntrees] = useState<EntreeTicklist[] | null>(null);
  const [erreur, setErreur] = useState("");
  const [chatOuvert, setChatOuvert] = useState(false);
  const [messageSync, setMessageSync] = useState("");
  const [syncEnCours, setSyncEnCours] = useState(false);

  const charger = () =>
    listerTicklist()
      .then(setEntrees)
      .catch((e: unknown) =>
        setErreur(e instanceof Error ? e.message : "Le carnet de croix n’a pas pu être chargé.")
      );

  useEffect(() => {
    charger();
  }, []);

  const synchroniserOblyk = async () => {
    setSyncEnCours(true);
    setMessageSync("");
    try {
      const rapport = await importerOblyk();
      await charger();
      setMessageSync(`${rapport.importes} importée(s), ${rapport.ignores} déjà au carnet.`);
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "L’import Oblyk a échoué.");
    } finally {
      setSyncEnCours(false);
    }
  };

  const telechargerExport8anu = async () => {
    setMessageSync("");
    try {
      const csv = await exporter8anu();
      const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const lien = document.createElement("a");
      lien.href = url;
      lien.download = `carnet-de-croix-${aujourdhui()}.csv`;
      lien.click();
      URL.revokeObjectURL(url);
      setMessageSync("Export 8a.nu téléchargé.");
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "L’export 8a.nu a échoué.");
    }
  };

  return (
    <main className="mx-auto flex min-h-full max-w-2xl flex-col bg-white pb-24 dark:bg-zinc-950">
      <header className="flex items-center justify-between px-4 pt-6 pb-4">
        <h1 className="text-2xl font-semibold text-zinc-900 dark:text-zinc-100">
          Carnet de croix
        </h1>
        <a
          href="/"
          className="min-h-11 rounded-lg border border-zinc-300 px-4 py-2 font-semibold text-zinc-900 dark:border-zinc-700 dark:text-zinc-100"
        >
          Accueil
        </a>
        <button
          type="button"
          onClick={() => setChatOuvert(true)}
          className="min-h-11 rounded-lg bg-zinc-900 px-4 font-semibold text-white dark:bg-zinc-100 dark:text-zinc-900"
        >
          Ajouter une croix
        </button>
      </header>
      <div className="flex flex-wrap gap-2 px-4 pb-3">
        <button
          type="button"
          onClick={synchroniserOblyk}
          disabled={syncEnCours}
          className="min-h-11 rounded-lg border border-zinc-300 px-4 text-sm font-semibold text-zinc-900 disabled:opacity-50 dark:border-zinc-700 dark:text-zinc-100"
        >
          Synchroniser Oblyk
        </button>
        <button
          type="button"
          onClick={telechargerExport8anu}
          className="min-h-11 rounded-lg border border-zinc-300 px-4 text-sm font-semibold text-zinc-900 dark:border-zinc-700 dark:text-zinc-100"
        >
          Exporter 8a.nu (CSV)
        </button>
      </div>
      {messageSync ? (
        <p role="status" className="px-4 pb-2 text-sm text-emerald-700 dark:text-emerald-400">
          {messageSync}
        </p>
      ) : null}
      {erreur ? (
        <p role="alert" className="px-4 pb-2 text-sm text-red-700 dark:text-red-400">
          {erreur}
        </p>
      ) : null}
      {entrees === null ? (
        <p className="px-4 text-sm text-zinc-500 dark:text-zinc-400">Chargement…</p>
      ) : entrees.length === 0 ? (
        <p className="px-4 text-sm text-zinc-500 dark:text-zinc-400">
          Aucune voie au carnet pour l’instant.
        </p>
      ) : (
        <ul className="border-y border-zinc-200 dark:border-zinc-800">
          {entrees.map((entree) => (
            <LigneTicklist key={entree.id} entree={entree} />
          ))}
        </ul>
      )}
      {chatOuvert ? (
        <ChatSaisie
          onEnregistre={(entree) => setEntrees((courantes) => [entree, ...(courantes ?? [])])}
          onFerme={() => setChatOuvert(false)}
        />
      ) : null}
    </main>
  );
};
