import { useState } from "react";

import type { CompteRenduSeance } from "./seance-du-jour";
import { enregistrerCR } from "./seance-du-jour";

/**
 * Le compte rendu (CR) rapide de la séance du jour (ticket #4) : chips pré-remplies (palier,
 * chutes, pompe par série, repos réels, durée) + gros CTA « Valider le CR » en thumb zone basse,
 * en bottom-sheet non modal — saisissable en < 30 s sur mobile, à une main (garde-fou AGENTS.md).
 * Le chat n'a rien à voir ici (ticket #56 séparé).
 */

// Cibles tactiles ≥ 44 pt, contraste ≥ 4.5:1 (texte clair sur fond sombre, dark mode par défaut).
const bouton =
  "min-h-[44px] min-w-[44px] rounded-xl bg-emerald-400 px-4 py-3 font-semibold text-neutral-950";
const boutonSecondaire =
  "min-h-[44px] min-w-[44px] rounded-xl border border-neutral-700 bg-neutral-900 px-4 py-3 font-semibold text-neutral-100";
const chip =
  "min-h-[44px] min-w-[44px] rounded-xl border border-neutral-700 bg-neutral-900 px-3 py-2 text-sm font-semibold text-neutral-100 aria-pressed:bg-emerald-400 aria-pressed:text-neutral-950";

/** Les chips de palier proposées : l'actuel, le proposé, le cran au-dessus, et « complet ». */
const paliersProposes = (actuel: string, propose: string): string[] => {
  const valeurs = new Set([actuel, propose]);
  if (/^\d+$/u.test(propose)) valeurs.add(String(Number(propose) + 1));
  valeurs.add("complet");
  return [...valeurs].sort((a, b) =>
    a === "complet" ? 1 : b === "complet" ? -1 : Number(a) - Number(b)
  );
};

const CHUTES = [0, 1, 2, 3]; // « 3+ » envoyé comme 3
const REPOS = [90, 120, 180, 240]; // minutes entre les séries
const DUREES = [45, 60, 75]; // minutes

interface Props {
  seanceId: number | null;
  palierActuel: string;
  palierPropose: string;
  /** Appelé après un CR enregistré (ex. rafraîchir le badge du cycle de la home). */
  onValide: (cr: CompteRenduSeance) => void;
}

export const CompteRendu = ({ seanceId, palierActuel, palierPropose, onValide }: Props) => {
  const [ouvert, setOuvert] = useState(false);
  const [palier, setPalier] = useState(palierPropose);
  const [chutes, setChutes] = useState(0);
  const [pompe, setPompe] = useState([5, 5, 5, 5]);
  const [repos, setRepos] = useState(180);
  const [duree, setDuree] = useState(60);
  const [enCours, setEnCours] = useState(false);
  const [erreur, setErreur] = useState("");
  const [message, setMessage] = useState("");

  const valider = async () => {
    if (seanceId == null || enCours) return;
    setEnCours(true);
    setErreur("");
    setMessage("");
    try {
      const cr = await enregistrerCR({
        seance_id: seanceId,
        palier,
        chutes,
        pompe_par_serie: pompe,
        repos_reels_minutes: repos,
        duree_minutes: duree,
      });
      setMessage(
        `CR enregistré — palier ${cr.palier_apres}` +
          (cr.repos_allonge ? " · repos allongé" : "") +
          ` · récup restante ${Math.floor(cr.recuperation_restante_minutes / 60)} h.`
      );
      onValide(cr);
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Le CR n’a pas pu être enregistré.");
    } finally {
      setEnCours(false);
    }
  };

  return (
    <>
      <button type="button" className={boutonSecondaire} onClick={() => setOuvert(true)}>
        Compte rendu
      </button>
      {ouvert && (
        <div
          role="dialog"
          aria-modal="false"
          aria-label="Compte rendu de séance"
          // Mobile : bottom-sheet ; desktop (md+) : panneau latéral fixe à droite (ADR 0002).
          className="fixed inset-x-0 bottom-0 z-10 rounded-t-2xl border border-neutral-800 bg-neutral-900 p-4 md:inset-x-auto md:inset-y-0 md:right-0 md:h-full md:w-96 md:rounded-l-2xl md:rounded-tr-none"
        >
          <div className="mx-auto flex max-w-2xl flex-col gap-3">
            <h2 className="text-lg font-semibold">Compte rendu de séance</h2>
            <fieldset className="flex flex-wrap items-center gap-2">
              <legend className="sr-only">Palier</legend>
              <span className="text-sm">Palier</span>
              {paliersProposes(palierActuel, palierPropose).map((valeur) => (
                <button
                  key={valeur}
                  type="button"
                  className={chip}
                  aria-pressed={palier === valeur}
                  onClick={() => setPalier(valeur)}
                >
                  {valeur}
                </button>
              ))}
            </fieldset>
            <fieldset className="flex flex-wrap items-center gap-2">
              <legend className="sr-only">Chutes</legend>
              <span className="text-sm">Chutes</span>
              {CHUTES.map((valeur) => (
                <button
                  key={valeur}
                  type="button"
                  className={chip}
                  aria-pressed={chutes === valeur}
                  onClick={() => setChutes(valeur)}
                >
                  {valeur === 3 ? "3+" : String(valeur)}
                </button>
              ))}
            </fieldset>
            <fieldset className="flex flex-col gap-2">
              <legend className="text-sm">Pompe par série (0-10)</legend>
              {[0, 1, 2, 3].map((i) => (
                <label key={i} className="flex min-h-[44px] items-center gap-2 text-sm">
                  <span className="flex-1">Série {i + 1}</span>
                  <input
                    type="number"
                    min={0}
                    max={10}
                    aria-label={`Pompe série ${i + 1}`}
                    className="w-20 rounded-lg border border-neutral-700 bg-neutral-950 px-2 py-1 text-neutral-100"
                    value={pompe[i]}
                    onChange={(e) => {
                      const valeur = Number(e.target.value);
                      if (Number.isInteger(valeur) && valeur >= 0 && valeur <= 10) {
                        setPompe(pompe.map((p, j) => (j === i ? valeur : p)));
                      }
                    }}
                  />
                </label>
              ))}
            </fieldset>
            <fieldset className="flex flex-wrap items-center gap-2">
              <legend className="sr-only">Repos réels entre les séries (minutes)</legend>
              <span className="text-sm">Repos réels</span>
              {REPOS.map((valeur) => (
                <button
                  key={valeur}
                  type="button"
                  className={chip}
                  aria-pressed={repos === valeur}
                  onClick={() => setRepos(valeur)}
                >
                  {valeur} min
                </button>
              ))}
            </fieldset>
            <fieldset className="flex flex-wrap items-center gap-2">
              <legend className="sr-only">Durée de la séance (minutes)</legend>
              <span className="text-sm">Durée</span>
              {DUREES.map((valeur) => (
                <button
                  key={valeur}
                  type="button"
                  className={chip}
                  aria-pressed={duree === valeur}
                  onClick={() => setDuree(valeur)}
                >
                  {valeur} min
                </button>
              ))}
            </fieldset>
            {erreur !== "" && (
              <p role="alert" className="text-sm text-red-400">
                {erreur}
              </p>
            )}
            {message !== "" && <p className="text-sm text-emerald-400">{message}</p>}
            {/* Gros CTA en thumb zone basse : la validation tient en un tap quand tout est conforme. */}
            <button
              type="button"
              className={`${bouton} w-full py-4 text-lg`}
              disabled={seanceId == null || enCours}
              onClick={() => void valider()}
            >
              Valider le CR
            </button>
            <button
              type="button"
              className={boutonSecondaire}
              onClick={() => setOuvert(false)}
            >
              Fermer
            </button>
          </div>
        </div>
      )}
    </>
  );
};
