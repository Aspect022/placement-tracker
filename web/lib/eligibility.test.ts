import { describe, expect, it } from "vitest";
import { evaluate, type PostCriteria, type StudentProfile } from "./eligibility";

const none: PostCriteria = {
  min_cgpa: null,
  min_tenth_pct: null,
  min_twelfth_pct: null,
  min_ug_pct: null,
  max_active_backlogs: null,
  allow_history_of_backlogs: null,
  departments: null,
  batches: null,
  diploma_allowed: null,
  gender: null,
  other_criteria: null,
};

const me: StudentProfile = {
  cgpa: 7.6,
  tenth_pct: 85,
  twelfth_pct: 78,
  diploma: false,
  active_backlogs: 0,
  backlog_history: false,
  department: "CSE",
  batch: 2026,
};

const post = (p: Partial<PostCriteria>) => ({ ...none, ...p });

describe("evaluate", () => {
  it("no criteria at all is open", () => {
    expect(evaluate(none, me).status).toBe("open");
  });

  it("all criteria pass -> eligible", () => {
    const r = evaluate(
      post({ min_cgpa: 7.5, min_tenth_pct: 60, min_twelfth_pct: 60, max_active_backlogs: 0, departments: ["CSE", "ISE"], batches: [2026] }),
      me,
    );
    expect(r.status).toBe("eligible");
    expect(r.reasons).toEqual([]);
  });

  it("CGPA below the cut-off fails with exact numbers", () => {
    const r = evaluate(post({ min_cgpa: 8 }), me);
    expect(r.status).toBe("ineligible");
    expect(r.reasons[0]).toBe("Needs CGPA 8 or more (you: 7.6)");
  });

  it("branch reasons keep their capitals", () => {
    const r = evaluate(post({ departments: ["ECE", "EEE"] }), me);
    expect(r.reasons[0]).toBe("Needs branch ECE, EEE (you: CSE)");
  });

  it("never rounds: 7.49 is below 7.5", () => {
    expect(evaluate(post({ min_cgpa: 7.5 }), { ...me, cgpa: 7.49 }).status).toBe("ineligible");
    expect(evaluate(post({ min_cgpa: 7.5 }), { ...me, cgpa: 7.5 }).status).toBe("eligible");
  });

  it.each<[string, Partial<PostCriteria>]>([
    ["tenth", { min_tenth_pct: 90 }],
    ["twelfth", { min_twelfth_pct: 80 }],
    ["department", { departments: ["ECE"] }],
    ["batch", { batches: [2025] }],
    ["backlogs", { max_active_backlogs: 0 }],
  ])("%s failure -> ineligible", (key, p) => {
    const profile = key === "backlogs" ? { ...me, active_backlogs: 1 } : me;
    const r = evaluate(post(p), profile);
    expect(r.status).toBe("ineligible");
    expect(r.checks.find((c) => c.key === key)?.result).toBe("fail");
  });

  it("allows up to N backlogs", () => {
    expect(evaluate(post({ max_active_backlogs: 2 }), { ...me, active_backlogs: 2 }).status).toBe("eligible");
  });

  it("history of backlogs", () => {
    expect(evaluate(post({ allow_history_of_backlogs: false }), { ...me, backlog_history: true }).status).toBe("ineligible");
    expect(evaluate(post({ allow_history_of_backlogs: false }), me).status).toBe("eligible");
  });

  it("diploma students excluded", () => {
    expect(evaluate(post({ diploma_allowed: false }), { ...me, diploma: true }).status).toBe("ineligible");
    expect(evaluate(post({ diploma_allowed: false }), me).status).toBe("eligible");
  });

  it("missing profile value -> check, with a prompt to add it", () => {
    const r = evaluate(post({ min_twelfth_pct: 60 }), { ...me, twelfth_pct: null });
    expect(r.status).toBe("check");
    expect(r.warnings[0]).toMatch(/Add your 12th/);
  });

  it("a failure wins over a missing value", () => {
    const r = evaluate(post({ min_cgpa: 9, min_twelfth_pct: 60 }), { ...me, twelfth_pct: null });
    expect(r.status).toBe("ineligible");
  });

  it("UG % without a conversion rule -> check", () => {
    expect(evaluate(post({ min_ug_pct: 60 }), me).status).toBe("check");
  });

  it("UG % converted with the college formula", () => {
    const vtu = { ugFormula: { scale: 10, offset: -7.5 } };
    expect(evaluate(post({ min_ug_pct: 60 }), me, vtu).status).toBe("eligible"); // 68.5%
    expect(evaluate(post({ min_ug_pct: 70 }), me, vtu).status).toBe("ineligible");
  });

  it("gender is never auto-failed", () => {
    expect(evaluate(post({ gender: "female" }), me).status).toBe("check");
  });

  it("other conditions are shown but don't block eligible", () => {
    const r = evaluate(post({ min_cgpa: 7, other_criteria: "2-year bond" }), me);
    expect(r.status).toBe("eligible");
    expect(r.warnings).toContain("Other conditions: 2-year bond");
  });

  it("only other conditions -> still not 'open' (there is something to read)", () => {
    expect(evaluate(post({ other_criteria: "2-year bond" }), me).status).toBe("eligible");
  });

  it("numeric strings from the database are handled", () => {
    const r = evaluate(post({ min_cgpa: "7.5" as unknown as number }), { ...me, cgpa: "7.6" as unknown as number });
    expect(r.status).toBe("eligible");
  });
});
