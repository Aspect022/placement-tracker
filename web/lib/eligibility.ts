/**
 * Eligibility engine (PLAN.md §11). Pure: same post + profile always gives the same answer.
 *
 * - A criterion that is null on the post was not mentioned and never counts against anyone.
 * - Any failed criterion -> "ineligible", with a reason naming the exact numbers.
 * - A criterion we can't check (missing profile value, gender, "other") -> "check".
 * - Criteria present and all pass -> "eligible". No criteria at all -> "open".
 * - Numbers are compared exactly (7.49 < 7.5), never rounded.
 */

export type Status = "eligible" | "open" | "check" | "ineligible";
export type CheckResult = "pass" | "fail" | "missing" | "manual";

export interface PostCriteria {
  min_cgpa: number | null;
  min_tenth_pct: number | null;
  min_twelfth_pct: number | null;
  min_ug_pct: number | null;
  max_active_backlogs: number | null;
  allow_history_of_backlogs: boolean | null;
  departments: string[] | null;
  batches: number[] | null;
  diploma_allowed: boolean | null;
  gender: string | null;
  other_criteria: string | null;
}

export interface StudentProfile {
  cgpa: number | null;
  tenth_pct: number | null;
  twelfth_pct: number | null;
  diploma: boolean;
  active_backlogs: number | null;
  backlog_history: boolean;
  department: string | null;
  batch: number | null;
}

/** CGPA -> percentage as `pct = cgpa * scale + offset`, e.g. VTU: scale 10, offset -7.5. */
export interface UgFormula {
  scale: number;
  offset: number;
}

export interface EligibilitySettings {
  ugFormula?: UgFormula | null;
}

export interface Check {
  key: string;
  label: string;
  requirement: string;
  yours: string;
  result: CheckResult;
}

export interface Evaluation {
  status: Status;
  reasons: string[];
  warnings: string[];
  checks: Check[];
}

const num = (v: unknown): number | null =>
  v === null || v === undefined || v === "" || Number.isNaN(Number(v)) ? null : Number(v);

const fmt = (n: number) => (Number.isInteger(n) ? String(n) : String(Number(n.toFixed(2))));

/** "Needs CGPA 8 or more", "Needs branch ECE, EEE": the first line a student reads. */
function needs(c: Check): string {
  switch (c.key) {
    case "cgpa":
      return `Needs CGPA ${c.requirement}`;
    case "tenth":
      return `Needs 10th ${c.requirement}`;
    case "twelfth":
      return `Needs 12th / diploma ${c.requirement}`;
    case "ug":
      return `Needs degree ${c.requirement}`;
    case "backlogs":
      return c.requirement === "None" ? "Needs no active backlogs" : `Needs ${c.requirement.toLowerCase()} active backlogs`;
    case "history":
      return "Needs no history of backlogs";
    case "department":
      return `Needs branch ${c.requirement}`;
    case "batch":
      return `Needs batch ${c.requirement}`;
    case "diploma":
      return "Not open to diploma / lateral entry";
    default:
      return `${c.label}: ${c.requirement}`;
  }
}

export function evaluate(
  post: PostCriteria,
  profile: StudentProfile,
  settings: EligibilitySettings = {},
): Evaluation {
  const checks: Check[] = [];

  const minimum = (key: string, label: string, required: unknown, yours: unknown, unit = "") => {
    const r = num(required);
    if (r === null) return;
    const y = num(yours);
    checks.push({
      key,
      label,
      requirement: `${fmt(r)}${unit} or more`,
      yours: y === null ? "Not in your profile" : `${fmt(y)}${unit}`,
      result: y === null ? "missing" : y >= r ? "pass" : "fail",
    });
  };

  minimum("cgpa", "CGPA", post.min_cgpa, profile.cgpa);
  minimum("tenth", "10th", post.min_tenth_pct, profile.tenth_pct, "%");
  minimum("twelfth", "12th / Diploma", post.min_twelfth_pct, profile.twelfth_pct, "%");

  const ug = num(post.min_ug_pct);
  if (ug !== null) {
    const cgpa = num(profile.cgpa);
    const f = settings.ugFormula;
    if (cgpa === null) {
      checks.push({ key: "ug", label: "Degree %", requirement: `${fmt(ug)}% or more`, yours: "Add your CGPA", result: "missing" });
    } else if (!f) {
      checks.push({
        key: "ug",
        label: "Degree %",
        requirement: `${fmt(ug)}% or more`,
        yours: `CGPA ${fmt(cgpa)} (no conversion rule set)`,
        result: "manual",
      });
    } else {
      const pct = cgpa * f.scale + f.offset;
      checks.push({
        key: "ug",
        label: "Degree %",
        requirement: `${fmt(ug)}% or more`,
        yours: `${fmt(pct)}% (from CGPA ${fmt(cgpa)})`,
        result: pct >= ug ? "pass" : "fail",
      });
    }
  }

  const maxBl = num(post.max_active_backlogs);
  if (maxBl !== null) {
    const y = num(profile.active_backlogs);
    checks.push({
      key: "backlogs",
      label: "Active backlogs",
      requirement: maxBl === 0 ? "None" : `At most ${maxBl}`,
      yours: y === null ? "Not in your profile" : String(y),
      result: y === null ? "missing" : y <= maxBl ? "pass" : "fail",
    });
  }

  if (post.allow_history_of_backlogs === false) {
    checks.push({
      key: "history",
      label: "Backlog history",
      requirement: "No history of backlogs",
      yours: profile.backlog_history ? "Has had backlogs" : "None",
      result: profile.backlog_history ? "fail" : "pass",
    });
  }

  if (post.departments && post.departments.length > 0) {
    const d = profile.department;
    checks.push({
      key: "department",
      label: "Branch",
      requirement: post.departments.join(", "),
      yours: d ?? "Not in your profile",
      result: !d ? "missing" : post.departments.includes(d) ? "pass" : "fail",
    });
  }

  if (post.batches && post.batches.length > 0) {
    const b = num(profile.batch);
    checks.push({
      key: "batch",
      label: "Batch",
      requirement: post.batches.join(", "),
      yours: b === null ? "Not in your profile" : String(b),
      result: b === null ? "missing" : post.batches.includes(b) ? "pass" : "fail",
    });
  }

  if (post.diploma_allowed === false) {
    checks.push({
      key: "diploma",
      label: "Diploma / lateral entry",
      requirement: "Not eligible",
      yours: profile.diploma ? "Diploma" : "Regular",
      result: profile.diploma ? "fail" : "pass",
    });
  }

  if (post.gender) {
    checks.push({
      key: "gender",
      label: "Candidates",
      requirement: `${post.gender[0].toUpperCase()}${post.gender.slice(1)} candidates only`,
      yours: "Check yourself",
      result: "manual",
    });
  }

  if (post.other_criteria) {
    checks.push({
      key: "other",
      label: "Other conditions",
      requirement: post.other_criteria,
      yours: "Read before applying",
      result: "manual",
    });
  }

  const reasons = checks.filter((c) => c.result === "fail").map((c) => `${needs(c)} (you: ${c.yours})`);
  const warnings = checks
    .filter((c) => c.result === "missing" || c.result === "manual")
    .map((c) => (c.result === "missing" ? `Add your ${c.label.toLowerCase()} to check this` : `${c.label}: ${c.requirement}`));

  let status: Status;
  if (checks.length === 0) status = "open";
  else if (reasons.length > 0) status = "ineligible";
  else if (checks.some((c) => c.result === "missing" || (c.result === "manual" && c.key !== "other"))) status = "check";
  else status = "eligible";

  return { status, reasons, warnings, checks };
}
