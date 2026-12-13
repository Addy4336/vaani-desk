import { describe, expect, it } from "vitest";
import { en, gu } from "./i18n";

// key -> sorted set of {placeholders}, so a translation that drops or renames one shows up in the diff
const placeholders = (d: Record<string, string>) =>
  Object.fromEntries(Object.entries(d).map(([k, v]) => [k, [...new Set([...v.matchAll(/\{(\w+)\}/g)].map((m) => m[1]))].sort()]));

describe("i18n", () => {
  it("en and gu have the same keys", () => expect(Object.keys(gu).sort()).toEqual(Object.keys(en).sort()));
  it("en and gu have the same {placeholders} per key", () => expect(placeholders(gu)).toEqual(placeholders(en)));
});
