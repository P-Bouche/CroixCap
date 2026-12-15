import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import type { FormEvent } from "react";

import { enregistrerProfil, fetchProfil } from "./api/profil";
import type { Cycle, PlanMacro, Profil, Radar } from "./api/profil";
import { fetchProtocole } from "./api/protocole";

/**
 * L'écran « Cycle & plan macro » (ticket #36) : module actif, palier actuel/proposé avec son
 * explication (GLOSSARY), récup restante, repos allongé, plan macro + jalons, radar 15 axes,
 * et édition du Profile existant (ADR 0003 : mono-utilisateur v1, jamais de création).
 */

// Cibles tactiles ≥ 44 pt, contraste ≥ 4.5:1 (texte clair sur fond sombre, dark mode par défaut).
const bouton =
  "min-h-[48px] min-w-[48px] rounded-xl bg-emerald-400 px-4 py-3 font-semibold text-neutral-950";
const boutonSecondaire =
  "min-h-[48px] min-w-[48px] rounded-xl border border-neutral-700 bg-neutral-900 px-4 py-3 font-semibold text-neutral-100";
const champ =
  "min-h-[48px] w-full rounded-xl border border-neutral-700 bg-neutral-900 px-3 py-2 text-neutral-100";

/** Formate une durée en minutes lisible d’un coup d’œil : « 24 h 00 » ou « 45 min ». */
const formatDuree = (minutes: number): string => {
  if (minutes >= 60) {
    const [h, m] = [Math.floor(minutes / 60), minutes % 60];
    return `${h} h ${String(m).padStart(2, "0")}`;
  }
  return `${minutes} min`;
};

const formatDate = (iso: string): string =>
  new Date(`${iso}T00:00:00`).toLocaleDateString("fr-FR", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });

const joli = (axe: string): string => axe.replaceAll("_", " ");

/** Le palier, expliqué comme dans le GLOSSARY : ne monte que sans chute, redescend sur chute en série 1-2. */
const EXPLICATION_PALIER =
  "Le palier est le niveau courant du cycle 4x4, de 1 à « complet » : il ne progresse que si la séance est sans chute, et redescend immédiatement en cas de chute en série 1-2.";

const SectionCycle = ({ cycle }: { cycle: Cycle }) => (
  <section
    aria-label="Cycle actif"
    className="rounded-2xl border border-neutral-800 bg-neutral-900 p-4"
  >
    <h2 className="text-lg font-semibold">Cycle actif</h2>
    <p className="mt-1 font-semibold">{cycle.module_actif}</p>
    <p className="text-sm text-neutral-400">{cycle.description_module}</p>
    <p className="mt-2">
      Palier actuel {cycle.palier_actuel} · proposé {cycle.palier_propose}
    </p>
    <p className="mt-1 text-sm text-neutral-400">{EXPLICATION_PALIER}</p>
    <p className="mt-2 text-sm">
      {cycle.recuperation_restante_minutes > 0
        ? `Récup restante : ${formatDuree(cycle.recuperation_restante_minutes)} (48 h minimum entre deux séances)`
        : "Récup OK (48 h écoulées)"}
      {cycle.repos_allonge ? " · repos allongé" : ""}
    </p>
  </section>
);

const SectionPlanMacro = ({ plan }: { plan: PlanMacro | null }) => (
  <section
    aria-label="Plan macro"
    className="rounded-2xl border border-neutral-800 bg-neutral-900 p-4"
  >
    <h2 className="text-lg font-semibold">Plan macro</h2>
    {plan === null ? (
      <p className="mt-1 text-sm text-neutral-400">Aucun plan macro enregistré.</p>
    ) : (
      <>
        <p className="mt-1 font-semibold">{plan.nom}</p>
        <p className="text-sm text-neutral-400">
          {formatDate(plan.date_debut)} → {formatDate(plan.date_fin)}
        </p>
        <h3 className="mt-3 font-semibold">Jalons</h3>
        <ul className="mt-1 flex flex-col gap-1">
          {plan.jalons.map((jalon, index) => (
            <li key={index} className="text-sm">
              <span className="font-medium">{String(jalon.nom ?? "")}</span>{" "}
              <span className="text-neutral-400">
                {[
                  jalon.jour ? String(jalon.jour) : null,
                  jalon.lieu ? String(jalon.lieu) : null,
                  jalon.recurrence ? String(jalon.recurrence) : null,
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </span>
            </li>
          ))}
        </ul>
        <h3 className="mt-3 font-semibold">Objectifs</h3>
        <ul className="mt-1 list-disc pl-5 text-sm text-neutral-300">
          {plan.objectifs.map((objectif) => (
            <li key={objectif}>{objectif}</li>
          ))}
        </ul>
      </>
    )}
  </section>
);

/** Le radar du grimpeur : 4 domaines, 15 axes notés 0-5, en lecture seule ici (éditable dans le profil). */
const SectionRadar = ({ radar }: { radar: Radar }) => (
  <section
    aria-label="Radar"
    className="rounded-2xl border border-neutral-800 bg-neutral-900 p-4"
  >
    <h2 className="text-lg font-semibold">Radar</h2>
    {Object.entries(radar).map(([domaine, axes]) => (
      <div key={domaine} className="mt-3">
        <h3 className="font-semibold">{domaine}</h3>
        <ul className="mt-1 flex flex-col gap-1">
          {Object.entries(axes).map(([axe, note]) => (
            <li key={axe} className="flex items-center gap-2 text-sm">
              <span className="w-40 shrink-0">{joli(axe)}</span>
              <span
                className="h-2 rounded-full bg-emerald-400"
                style={{ width: `${(note / 5) * 100}%`, minWidth: "8px" }}
              />
              <span className="text-neutral-400">{`${note}/5`}</span>
            </li>
          ))}
        </ul>
      </div>
    ))}
  </section>
);

/** Édition du Profile existant (objectifs, N max, N à vue, radar, +/−) — POST /api/v1/profil. */
const FormulaireProfil = ({ profil }: { profil: Profil }) => {
  const queryClient = useQueryClient();
  const [objectifPrincipal, setObjectifPrincipal] = useState(profil.objectif_principal);
  const [objectifs, setObjectifs] = useState(profil.objectifs_secondaires.join("\n"));
  const [nMax, setNMax] = useState(profil.n_max);
  const [nAVue, setNAVue] = useState(profil.n_a_vue);
  const [plus, setPlus] = useState(profil.plus);
  const [moins, setMoins] = useState(profil.moins);
  const [radar, setRadar] = useState<Radar>(profil.radar);
  const [enCours, setEnCours] = useState(false);
  const [message, setMessage] = useState("");

  const soumettre = async (event: FormEvent) => {
    event.preventDefault();
    setEnCours(true);
    setMessage("");
    try {
      await enregistrerProfil({
        objectif_principal: objectifPrincipal,
        objectifs_secondaires: objectifs
          .split("\n")
          .map((ligne) => ligne.trim())
          .filter(Boolean),
        n_max: nMax,
        n_a_vue: nAVue,
        radar,
        plus,
        moins,
      });
      setMessage("Profil enregistré.");
      await queryClient.invalidateQueries({ queryKey: ["profil"] });
    } catch (e) {
      setMessage(e instanceof Error ? e.message : "Le profil n’a pas pu être enregistré.");
    } finally {
      setEnCours(false);
    }
  };

  return (
    <section
      aria-label="Éditer le profil"
      className="rounded-2xl border border-neutral-800 bg-neutral-900 p-4"
    >
      <h2 className="text-lg font-semibold">Profil — {profil.nom}</h2>
      <form className="mt-3 flex flex-col gap-3" onSubmit={soumettre}>
        <div>
          <label htmlFor="objectif-principal" className="mb-1 block text-sm">
            Objectif principal
          </label>
          <input
            id="objectif-principal"
            className={champ}
            value={objectifPrincipal}
            onChange={(e) => setObjectifPrincipal(e.target.value)}
          />
        </div>
        <div>
          <label htmlFor="objectifs-secondaires" className="mb-1 block text-sm">
            Objectifs secondaires (un par ligne)
          </label>
          <textarea
            id="objectifs-secondaires"
            className={champ}
            rows={3}
            value={objectifs}
            onChange={(e) => setObjectifs(e.target.value)}
          />
        </div>
        <div className="flex gap-3">
          <div className="flex-1">
            <label htmlFor="n-max" className="mb-1 block text-sm">
              N max
            </label>
            <input
              id="n-max"
              className={champ}
              value={nMax}
              onChange={(e) => setNMax(e.target.value)}
            />
          </div>
          <div className="flex-1">
            <label htmlFor="n-a-vue" className="mb-1 block text-sm">
              N à vue
            </label>
            <input
              id="n-a-vue"
              className={champ}
              value={nAVue}
              onChange={(e) => setNAVue(e.target.value)}
            />
          </div>
        </div>
        <div>
          <label htmlFor="plus" className="mb-1 block text-sm">
            +
          </label>
          <textarea
            id="plus"
            className={champ}
            rows={2}
            value={plus}
            onChange={(e) => setPlus(e.target.value)}
          />
        </div>
        <div>
          <label htmlFor="moins" className="mb-1 block text-sm">
            −
          </label>
          <textarea
            id="moins"
            className={champ}
            rows={2}
            value={moins}
            onChange={(e) => setMoins(e.target.value)}
          />
        </div>
        <fieldset>
          <legend className="text-sm">Radar (0-5 par axe)</legend>
          {Object.entries(radar).map(([domaine, axes]) => (
            <div key={domaine} className="mt-2">
              <p className="text-sm font-semibold">{domaine}</p>
              <div className="mt-1 grid grid-cols-2 gap-2">
                {Object.entries(axes).map(([axe, note]) => (
                  <label key={axe} className="flex items-center gap-2 text-sm">
                    <span className="flex-1">{joli(axe)}</span>
                    <input
                      type="number"
                      min={0}
                      max={5}
                      aria-label={axe}
                      className="w-16 rounded-lg border border-neutral-700 bg-neutral-950 px-2 py-1 text-neutral-100"
                      value={note}
                      onChange={(e) => {
                        if (e.target.value.trim() === "") return; // vider la case ne remet pas l'axe à 0
                        const valeur = Number(e.target.value);
                        if (Number.isInteger(valeur) && valeur >= 0 && valeur <= 5) {
                          setRadar({ ...radar, [domaine]: { ...axes, [axe]: valeur } });
                        }
                      }}
                    />
                  </label>
                ))}
              </div>
            </div>
          ))}
        </fieldset>
        <button type="submit" className={bouton} disabled={enCours}>
          Enregistrer le profil
        </button>
        {message !== "" && <p className="text-sm">{message}</p>}
      </form>
    </section>
  );
};

/** Vague 4 (#80) : le protocole personnel, versionné — version courante + provenance des valeurs. */
const SectionProtocole = () => {
  const { data, isPending, isError } = useQuery({
    queryKey: ["protocole"],
    queryFn: fetchProtocole,
    retry: false,
  });

  if (isPending) return null;
  if (isError || !data) {
    // Pas encore de protocole généré (GET 404) : état explicite plutôt que section absente.
    return (
      <section
        aria-label="Protocole personnel"
        className="rounded-2xl border border-neutral-800 bg-neutral-900 p-4"
      >
        <h2 className="text-lg font-semibold">Mon protocole</h2>
        <p className="mt-1 text-sm text-neutral-400">
          Aucun protocole généré pour l’instant — il sera versionné ici dès sa première validation.
        </p>
      </section>
    );
  }
  const provenances = Object.entries(data.provenance)
    .map(([cle, p]) => `${cle} (${String(p)})`)
    .join(", ");
  return (
    <section
      aria-label="Protocole personnel"
      className="rounded-2xl border border-neutral-800 bg-neutral-900 p-4"
    >
      <h2 className="text-lg font-semibold">Mon protocole</h2>
      <p className="mt-1 text-sm">
        Version {data.version} · {new Date(data.created_at).toLocaleDateString("fr-FR")}
      </p>
      {provenances !== "" && (
        <p className="mt-1 text-sm text-neutral-400">Provenance : {provenances}</p>
      )}
    </section>
  );
};

/** L'écran « Cycle & plan macro » : cycle actif, plan macro, protocole versionné, radar, édition du profil. */
export const CycleEtProfil = () => {
  const { data, isPending, isError, refetch } = useQuery({
    queryKey: ["profil"],
    queryFn: fetchProfil,
  });

  return (
    <main className="mx-auto flex min-h-full max-w-2xl flex-col gap-4 bg-neutral-950 p-4 text-neutral-100">
      <header className="flex items-center justify-between gap-2">
        <h1 className="text-2xl font-semibold">Cycle & plan macro</h1>
        <a href="/" className={boutonSecondaire}>
          Accueil
        </a>
      </header>
      {isPending && <p className="text-sm text-neutral-400">Chargement…</p>}
      {isError && (
        <div>
          <p role="alert" className="text-sm text-red-400">
            Impossible de charger le cycle et le profil.
          </p>
          <button
            type="button"
            className={boutonSecondaire + " mt-2"}
            onClick={() => void refetch()}
          >
            Réessayer
          </button>
        </div>
      )}
      {data && (
        <>
          <SectionCycle cycle={data.cycle} />
          <SectionPlanMacro plan={data.plan_macro} />
          <SectionProtocole />
          <SectionRadar radar={data.profil.radar} />
          <FormulaireProfil key={data.profil.id} profil={data.profil} />
        </>
      )}
    </main>
  );
};
