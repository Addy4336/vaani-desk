import { describe, expect, it } from "vitest";
import { templates } from "./templates";

describe("templates", () => {
  it("have unique keys", () => expect(new Set(templates.map((t) => t.key)).size).toBe(templates.length));
  it.each(templates)("$key: slots are HH:MM", ({ config }) => {
    for (const s of config.slots) expect(s).toMatch(/^([01]\d|2[0-3]):[0-5]\d$/);
  });
  // creation swaps example[l] for the real name, so each greeting must contain it
  it.each(templates)("$key: greetings in gu, hi and en name the business", ({ config, example }) => {
    for (const l of ["gu", "hi", "en"] as const) expect(config.greeting[l]).toContain(example[l]);
  });
});
