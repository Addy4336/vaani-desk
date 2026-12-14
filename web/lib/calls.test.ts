import { describe, expect, it, vi } from "vitest";

vi.mock("./supabase", () => ({ supabase: {} })); // the real client needs env keys; these functions never query
import { duration, istDay, relative } from "./calls";

describe("istDay", () => {
  it("turns over at IST midnight, 18:30 UTC", () => {
    expect(istDay(new Date("2026-12-12T18:29:59Z"))).toBe("2026-12-12");
    expect(istDay(new Date("2026-12-12T18:30:00Z"))).toBe("2026-12-13");
  });
});

describe("relative", () => {
  const now = Date.parse("2026-12-13T12:00:00Z");
  it("says just now under a minute, in both interface languages", () => {
    expect(relative("2026-12-13T11:59:30Z", "en", now)).toBe("just now");
    expect(relative("2026-12-13T11:59:30Z", "gu", now)).toBe("હમણાં જ");
  });
  it("uses the largest whole unit", () => {
    expect(relative("2026-12-13T11:55:00Z", "en", now)).toBe("5 minutes ago");
    expect(relative("2026-12-13T09:00:00Z", "en", now)).toBe("3 hours ago");
    expect(relative("2026-12-12T12:00:00Z", "en", now)).toBe("yesterday");
  });
});

describe("duration", () => {
  it("shows a dash for an unfinished call and m:ss otherwise", () => {
    expect(duration(null)).toBe("—");
    expect(duration(65)).toBe("1:05");
    expect(duration(59.6)).toBe("1:00");
  });
});
