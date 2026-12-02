import type { PostCriteria } from "@/lib/eligibility";

const n = (v: unknown) => (v === null || v === undefined ? null : Number(v));
const f = (x: number) => (Number.isInteger(x) ? String(x) : String(Number(x.toFixed(2))));

/** One short line: "CGPA ≥ 7.5 · CSE, ISE · 2026 · No backlogs". Empty when nothing is stated. */
export function criteriaSummary(p: PostCriteria): string {
  const parts: string[] = [];
  const cgpa = n(p.min_cgpa);
  if (cgpa !== null) parts.push(`CGPA ≥ ${f(cgpa)}`);
  const pcts = [n(p.min_tenth_pct), n(p.min_twelfth_pct), n(p.min_ug_pct)];
  if (pcts.every((x) => x !== null) && new Set(pcts).size === 1) parts.push(`${f(pcts[0]!)}% throughout`);
  else {
    if (pcts[0] !== null) parts.push(`10th ≥ ${f(pcts[0])}%`);
    if (pcts[1] !== null) parts.push(`12th ≥ ${f(pcts[1])}%`);
    if (pcts[2] !== null) parts.push(`UG ≥ ${f(pcts[2])}%`);
  }
  if (p.departments?.length) parts.push(p.departments.length > 5 ? `${p.departments.length} branches` : p.departments.join(", "));
  if (p.batches?.length) parts.push(p.batches.join(" & "));
  const bl = n(p.max_active_backlogs);
  if (bl === 0) parts.push(p.allow_history_of_backlogs === false ? "No backlog history" : "No backlogs");
  else if (bl !== null) parts.push(`≤ ${bl} backlogs`);
  if (p.gender) parts.push(`${p.gender} only`);
  return parts.join(" · ");
}
