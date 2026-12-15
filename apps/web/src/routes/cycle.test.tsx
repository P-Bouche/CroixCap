import { describe, expect, test } from "bun:test";

import { Route } from "./cycle";

describe("la route /cycle", () => {
  test("ne revendique pas la landing : `/` reste sur la home et son chatbot", () => {
    expect(Route.options.staticData?.landing).toBeFalsy();
  });
});
