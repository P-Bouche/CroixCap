import { createFileRoute } from "@tanstack/react-router";

import { CarnetDeCroix } from "../carnet-de-croix";

// No landing claim: `/` stays on the home (Starter) with its chat bottom-sheet; the carnet is
// reached from the home's nav link.
export const Route = createFileRoute("/carnet-de-croix")({
  component: CarnetDeCroix,
});
