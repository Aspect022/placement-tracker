import { describe, expect, it } from "vitest";
import { deadlineLabel } from "@/lib/format";

const now = Date.parse("2027-01-01T10:45:00+05:30");
const label = (iso: string, at = now) => deadlineLabel(iso, at)?.text.toLowerCase();

describe("deadlineLabel", () => {
  it("counts calendar days in India", () => {
    expect(label("2027-01-01T23:59:00+05:30")).toMatch(/^closes today, 11:59/);
    expect(label("2027-01-02T23:59:00+05:30")).toMatch(/^closes tomorrow, 11:59/);
    expect(label("2027-01-03T09:00:00+05:30")).toBe("closes in 2 days");
    expect(label("2027-01-07T18:00:00+05:30")).toBe("closes in 6 days");
    expect(label("2027-01-09T18:00:00+05:30")).toMatch(/^closes 9 jan/);
  });

  it("is right just after midnight in India, when it is still yesterday in UTC", () => {
    expect(label("2027-01-02T23:59:00+05:30", Date.parse("2027-01-02T00:10:00+05:30"))).toMatch(/^closes today/);
  });

  it("says when a deadline has passed", () => {
    expect(label("2026-12-31T18:00:00+05:30")).toBe("closed 31 dec");
    expect(deadlineLabel(null, now)).toBeNull();
  });
});
