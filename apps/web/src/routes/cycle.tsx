import { createFileRoute } from "@tanstack/react-router";

import { CycleEtProfil } from "../cycle";

// No landing claim: `/` stays on the home; the cycle screen is reached from the home's nav link.
export const Route = createFileRoute("/cycle")({
  component: CycleEtProfil,
});
