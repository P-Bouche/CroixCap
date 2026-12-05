import { createFileRoute } from "@tanstack/react-router";

import { CarnetDeCroix } from "../carnet-de-croix";

// The landing claim: `/` redirects here, so the carnet de croix is the home, glanceable.
export const Route = createFileRoute("/carnet-de-croix")({
  staticData: { landing: true },
  component: CarnetDeCroix,
});
