import { describe, expect, it } from "vitest";
import { renameGreetings, slugify } from "./agent";

describe("slugify", () => {
  it("lowercases and joins words with one underscore", () => expect(slugify("Dr Shah's Dental-Care!")).toBe("dr_shah_s_dental_care"));
  it("caps at 40 characters", () => expect(slugify("x".repeat(50))).toBe("x".repeat(40)));
  it("leaves no trailing underscore where the cap cuts after a word", () => expect(slugify("a".repeat(39) + " bcd")).toBe("a".repeat(39)));
  it("gives an empty slug for a Gujarati-only name", () => expect(slugify("શાહ પેથોલોજી લેબ")).toBe(""));
});

describe("renameGreetings", () => {
  const greeting = { gu: "નમસ્તે, Shah Lab માં આપનું સ્વાગત છે.", en: "Hello, welcome to Shah Lab. Shah Lab opens at 7." };

  it("swaps every occurrence of the old name in every language", () =>
    expect(renameGreetings(greeting, "Shah Lab", "Patel Lab")).toEqual({
      gu: "નમસ્તે, Patel Lab માં આપનું સ્વાગત છે.",
      en: "Hello, welcome to Patel Lab. Patel Lab opens at 7.",
    }));
  it("skips a partial old name from a keystroke, so 'H' never rewrites 'Hello'", () => {
    expect(renameGreetings(greeting, "H", "Hi Lab")).toBeNull();
    expect(renameGreetings(greeting, "Sh", "Patel Lab")).toBeNull();
  });
  it("skips an emptied or unchanged name", () => {
    expect(renameGreetings(greeting, "Shah Lab", "")).toBeNull();
    expect(renameGreetings(greeting, "Shah Lab", "Shah Lab")).toBeNull();
  });
  it("keeps $ in the new name literal", () =>
    expect(renameGreetings({ en: "Hi from Shah Lab" }, "Shah Lab", "Lab $& Co $1")).toEqual({ en: "Hi from Lab $& Co $1" }));
});
