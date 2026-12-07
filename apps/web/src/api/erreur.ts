/**
 * L'erreur d'une réponse HTTP refusée, partagée par toute la couche API web : le `detail` renvoyé
 * par l'API (message, ou problèmes de champs d'un 422 joints par « · ») s'il est lisible, sinon le
 * message par défaut (ou « La requête a échoué (<status>). »).
 */
export const erreurHttp = async (res: Response, defaut?: string): Promise<Error> => {
  const repli = defaut ?? `La requête a échoué (${res.status}).`;
  try {
    const body = (await res.json()) as { detail?: string | { msg?: string }[] };
    if (typeof body.detail === "string" && body.detail !== "") return new Error(body.detail);
    if (Array.isArray(body.detail)) {
      const messages = body.detail.map((p) => p.msg ?? "").filter(Boolean);
      if (messages.length > 0) return new Error(messages.join(" · "));
    }
  } catch {
    // Body illisible : le message par défaut parle.
  }
  return new Error(repli);
};
