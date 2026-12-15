import { describe, expect, test } from "bun:test";

import { Route } from "./carnet-de-croix";

describe("la route /carnet-de-croix", () => {
  test("ne revendique pas la landing : `/` reste sur la home et son chatbot", () => {
    expect(Route.options.staticData?.landing).toBeFalsy();
  });
});
