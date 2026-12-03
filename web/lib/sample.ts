import type { FeedItem, Post } from "@/lib/data";
import { evaluate, type StudentProfile } from "@/lib/eligibility";

/**
 * Product preview for the signed-out landing page: invented companies (the same ones as the
 * parser's synthetic fixtures), run through the real eligibility engine for a sample student.
 */
const student: StudentProfile = {
  cgpa: 7.6,
  tenth_pct: 88,
  twelfth_pct: 81,
  diploma: false,
  active_backlogs: 0,
  backlog_history: false,
  department: "CSE",
  batch: 2026,
};

const none = {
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

export function sampleFeed(now: number): FeedItem[] {
  const h = 3_600_000;
  const posts: Post[] = [
    {
      ...none,
      id: 1, group_id: 0, message_id: 1, kind: "opportunity",
      company: "Nimbus Analytics", role: "Associate Software Engineer", title: "", summary: "",
      compensation: "6.5 LPA", location: "Bengaluru", round_label: null, links: [],
      parent_post_id: null, duplicate_of: null,
      deadline: new Date(now + 4 * 24 * h).toISOString(), posted_at: new Date(now - 2 * h).toISOString(),
      min_cgpa: 7, departments: ["CSE", "ISE", "ECE", "AIML"], batches: [2026], max_active_backlogs: 0,
      tg_groups: { title: "Placement Cell", slug: "x" },
    },
    {
      ...none,
      id: 2, group_id: 0, message_id: 2, kind: "opportunity",
      company: "Orbitron Systems", role: "Graduate Engineer Trainee", title: "", summary: "",
      compensation: "₹25,000 / month", location: null, round_label: null, links: [],
      parent_post_id: null, duplicate_of: null,
      deadline: new Date(now + 9 * h).toISOString(), posted_at: new Date(now - 26 * h).toISOString(),
      min_tenth_pct: 65, min_twelfth_pct: 65, batches: [2025, 2026],
      tg_groups: { title: "Placement Updates 2026", slug: "y" },
    },
    {
      ...none,
      id: 3, group_id: 0, message_id: 3, kind: "opportunity",
      company: "Kestrel Labs", role: "Data Analyst Intern", title: "", summary: "",
      compensation: "30k / month", location: "Remote", round_label: null, links: [],
      parent_post_id: null, duplicate_of: null,
      deadline: new Date(now + 6 * 24 * h).toISOString(), posted_at: new Date(now - 30 * h).toISOString(),
      min_cgpa: 8, departments: ["CSE", "ISE", "AIDS"], batches: [2026],
      tg_groups: { title: "Placement Cell", slug: "x" },
    },
  ];
  return posts.map((p, i) => ({
    ...p,
    evaluation: evaluate(p, student),
    application: null,
    updates: i === 0 ? 1 : 0,
  }));
}
