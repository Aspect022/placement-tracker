import "server-only";
import { cache } from "react";
import { redirect } from "next/navigation";
import { evaluate, type Evaluation, type PostCriteria, type UgFormula } from "@/lib/eligibility";
import { hasSupabase } from "@/lib/supabase/config";
import { createClient } from "@/lib/supabase/server";

export interface Profile {
  user_id: string;
  full_name: string | null;
  usn: string | null;
  department: string | null;
  batch: number | null;
  cgpa: number | null;
  tenth_pct: number | null;
  twelfth_pct: number | null;
  diploma: boolean;
  active_backlogs: number;
  backlog_history: boolean;
  telegram_user_id: number | null;
  telegram_username: string | null;
  telegram_name: string | null;
  onboarded_at: string | null;
}

export interface Link {
  label: string;
  url: string;
}

export interface Post extends PostCriteria {
  id: number;
  group_id: number;
  message_id: number;
  kind: "opportunity" | "result" | "update" | "announcement" | "unsorted";
  company: string | null;
  role: string | null;
  title: string;
  summary: string;
  deadline: string | null;
  compensation: string | null;
  location: string | null;
  round_label: string | null;
  links: Link[];
  parent_post_id: number | null;
  duplicate_of: number | null;
  posted_at: string;
  tg_groups: { title: string; slug: string } | null;
}

export interface FeedItem extends Post {
  evaluation: Evaluation;
  application: "applied" | "not_interested" | null;
  updates: number;
}

const POST_COLUMNS =
  "id,group_id,message_id,kind,company,role,title,summary,deadline,compensation,location,round_label," +
  "links,parent_post_id,duplicate_of,posted_at,min_cgpa,min_tenth_pct,min_twelfth_pct,min_ug_pct," +
  "max_active_backlogs,allow_history_of_backlogs,departments,batches,diploma_allowed,gender," +
  "other_criteria,tg_groups(title,slug)";

export const getUser = cache(async () => {
  if (!hasSupabase) return null;
  const supabase = await createClient();
  const { data } = await supabase.auth.getUser();
  return data.user;
});

export const getProfile = cache(async (): Promise<Profile | null> => {
  const user = await getUser();
  if (!user) return null;
  const supabase = await createClient();
  const { data } = await supabase.from("profiles").select("*").eq("user_id", user.id).maybeSingle();
  return (data as Profile | null) ?? null;
});

/** For app pages: signed in, verified through Telegram, and profile filled in. */
export async function requireStudent(): Promise<Profile> {
  const profile = await getProfile();
  if (!profile) redirect("/");
  if (!profile.onboarded_at) redirect("/onboarding");
  return profile;
}

export const getSettings = cache(async () => {
  const supabase = await createClient();
  const { data } = await supabase.from("app_settings").select("key,value");
  const map = Object.fromEntries((data ?? []).map((r) => [r.key, r.value]));
  const f = map.ug_percent_formula as UgFormula | null | undefined;
  return {
    usnRegex: typeof map.usn_regex === "string" ? (map.usn_regex as string) : null,
    ugFormula: f && typeof f.scale === "number" && typeof f.offset === "number" ? f : null,
  };
});

export const getDepartments = cache(async () => {
  const supabase = await createClient();
  const { data } = await supabase.from("departments").select("code,name").order("name");
  return (data ?? []) as { code: string; name: string }[];
});

export async function getLastSync() {
  const supabase = await createClient();
  const { data } = await supabase
    .from("sync_runs")
    .select("started_at,finished_at,status")
    .not("finished_at", "is", null)
    .order("started_at", { ascending: false })
    .limit(1)
    .maybeSingle();
  return data as { started_at: string; finished_at: string; status: string } | null;
}

export async function getFeed(profile: Profile): Promise<FeedItem[]> {
  const supabase = await createClient();
  const since = new Date(Date.now() - 120 * 24 * 3600 * 1000).toISOString();
  const [{ data: posts }, { data: apps }, settings] = await Promise.all([
    supabase
      .from("posts")
      .select(POST_COLUMNS)
      .is("duplicate_of", null)
      .gte("posted_at", since)
      .order("posted_at", { ascending: false })
      .limit(500),
    supabase.from("applications").select("post_id,status"),
    getSettings(),
  ]);
  const rows = (posts ?? []) as unknown as Post[];
  const appMap = new Map((apps ?? []).map((a) => [a.post_id as number, a.status as FeedItem["application"]]));
  const updates = new Map<number, number>();
  for (const p of rows) if (p.parent_post_id) updates.set(p.parent_post_id, (updates.get(p.parent_post_id) ?? 0) + 1);

  return rows.map((p) => ({
    ...p,
    evaluation: evaluate(p, profile, { ugFormula: settings.ugFormula }),
    application: appMap.get(p.id) ?? null,
    updates: updates.get(p.id) ?? 0,
  }));
}

export async function getPostDetail(id: number, profile: Profile) {
  const supabase = await createClient();
  const { data: row } = await supabase.from("posts").select(POST_COLUMNS).eq("id", id).maybeSingle();
  if (!row) return null;
  const post = row as unknown as Post;
  const [{ data: message }, { data: files }, { data: children }, { data: dupes }, { data: app }, settings] =
    await Promise.all([
      supabase
        .from("tg_messages")
        .select("text,link,edited_at")
        .eq("group_id", post.group_id)
        .eq("message_id", post.message_id)
        .maybeSingle(),
      supabase
        .from("attachments")
        .select("id,file_name,kind,size_bytes,storage_path,skipped_reason")
        .eq("group_id", post.group_id)
        .eq("message_id", post.message_id),
      supabase
        .from("posts")
        .select("id,kind,title,summary,posted_at,round_label,tg_groups(title)")
        .eq("parent_post_id", post.id)
        .order("posted_at", { ascending: true }),
      supabase.from("posts").select("id,tg_groups(title)").eq("duplicate_of", post.id),
      supabase.from("applications").select("status").eq("post_id", post.id).maybeSingle(),
      getSettings(),
    ]);
  return {
    post,
    evaluation: evaluate(post, profile, { ugFormula: settings.ugFormula }),
    message: message as { text: string; link: string | null; edited_at: string | null } | null,
    files: (files ?? []) as {
      id: string;
      file_name: string | null;
      kind: string;
      size_bytes: number | null;
      storage_path: string | null;
      skipped_reason: string | null;
    }[],
    children: (children ?? []) as unknown as {
      id: number;
      kind: string;
      title: string;
      summary: string;
      posted_at: string;
      round_label: string | null;
      tg_groups: { title: string } | null;
    }[],
    alsoIn: ((dupes ?? []) as unknown as { id: number; tg_groups: { title: string } | null }[])
      .map((d) => d.tg_groups?.title)
      .filter(Boolean) as string[],
    application: (app?.status ?? null) as FeedItem["application"],
  };
}

export interface GroupRow {
  id: number;
  slug: string;
  title: string;
  chat_kind: string;
  group_type: string;
  require_membership: boolean;
  members_visible: boolean | null;
  needs_code: boolean;
  is_member: boolean;
  subscribed: boolean;
  can_join: boolean;
  last_synced_at: string | null;
}

export async function getGroups(): Promise<GroupRow[]> {
  const supabase = await createClient();
  const { data } = await supabase.rpc("my_groups");
  return (data ?? []) as GroupRow[];
}
