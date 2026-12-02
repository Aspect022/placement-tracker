"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { getSettings, getUser } from "@/lib/data";
import { createAdminClient } from "@/lib/supabase/admin";
import { createClient } from "@/lib/supabase/server";

export interface FormState {
  error?: string;
  fieldErrors?: Record<string, string>;
  ok?: boolean;
  /** What was submitted, so the form can show it again after an error. */
  values?: Record<string, string>;
}

const echo = (form: FormData) =>
  Object.fromEntries([...form.entries()].filter(([k, v]) => typeof v === "string" && !k.startsWith("$")).map(([k, v]) => [k, String(v)]));

function numberField(form: FormData, name: string, min: number, max: number, errors: Record<string, string>, label: string, required = false) {
  const raw = String(form.get(name) ?? "").trim();
  if (raw === "") {
    if (required) errors[name] = `Enter your ${label}`;
    return null;
  }
  const n = Number(raw);
  if (!Number.isFinite(n) || n < min || n > max) {
    errors[name] = `${label} must be between ${min} and ${max}`;
    return null;
  }
  return n;
}

export async function saveProfile(_: FormState, form: FormData): Promise<FormState> {
  const user = await getUser();
  if (!user) redirect("/");
  const settings = await getSettings();
  const errors: Record<string, string> = {};

  const fullName = String(form.get("full_name") ?? "").trim().replace(/\s+/g, " ");
  if (fullName.length < 2) errors.full_name = "Enter your full name as in college records";

  const usn = String(form.get("usn") ?? "").toUpperCase().replace(/[\s.\-]/g, "");
  if (!usn) errors.usn = "Enter your USN";
  else if (settings.usnRegex && !new RegExp(settings.usnRegex).test(usn)) errors.usn = "That doesn't look like a USN from this college (e.g. 1AB21CS001)";

  const department = String(form.get("department") ?? "") || null;
  if (!department) errors.department = "Choose your branch";

  const batch = numberField(form, "batch", 2015, 2040, errors, "Graduation year", true);
  const cgpa = numberField(form, "cgpa", 0, 10, errors, "CGPA", true);
  const tenth = numberField(form, "tenth_pct", 0, 100, errors, "10th %");
  const twelfth = numberField(form, "twelfth_pct", 0, 100, errors, "12th / Diploma %");
  const backlogs = numberField(form, "active_backlogs", 0, 50, errors, "Active backlogs") ?? 0;

  if (Object.keys(errors).length) return { fieldErrors: errors, values: echo(form) };

  const supabase = await createClient();
  const { data: current } = await supabase.from("profiles").select("onboarded_at").eq("user_id", user.id).maybeSingle();
  const { error } = await supabase
    .from("profiles")
    .update({
      full_name: fullName,
      usn,
      department,
      batch,
      cgpa,
      tenth_pct: tenth,
      twelfth_pct: twelfth,
      diploma: form.get("diploma") === "on",
      active_backlogs: backlogs,
      backlog_history: form.get("backlog_history") === "on",
      onboarded_at: current?.onboarded_at ?? new Date().toISOString(),
    })
    .eq("user_id", user.id);

  if (error) {
    if (error.code === "23505")
      return { fieldErrors: { usn: "This USN is already used by another account" }, values: echo(form) };
    return { error: "Couldn't save. Try again.", values: echo(form) };
  }
  revalidatePath("/", "layout");
  if (!current?.onboarded_at) redirect("/groups");
  return { ok: true };
}

export async function joinGroup(_: FormState, form: FormData): Promise<FormState> {
  const supabase = await createClient();
  const gid = Number(form.get("group_id"));
  const code = String(form.get("code") ?? "").trim() || null;
  const { data, error } = await supabase.rpc("join_group", { gid, code });
  if (error) return { error: "Couldn't join. Try again." };
  const messages: Record<string, string> = {
    not_member: "Your Telegram account isn't in this group yet.",
    wrong_code: "That code isn't right. It's posted inside the channel.",
    not_verified: "Sign in with Telegram first.",
    not_found: "This group isn't available any more.",
  };
  if (data !== "joined") return { error: messages[data as string] ?? "Couldn't join." };
  revalidatePath("/", "layout");
  return { ok: true };
}

export async function leaveGroup(form: FormData) {
  const user = await getUser();
  if (!user) redirect("/");
  const supabase = await createClient();
  await supabase.from("subscriptions").delete().eq("user_id", user.id).eq("group_id", Number(form.get("group_id")));
  revalidatePath("/", "layout");
}

export async function setApplication(form: FormData) {
  const user = await getUser();
  if (!user) redirect("/");
  const postId = Number(form.get("post_id"));
  const status = String(form.get("status"));
  const supabase = await createClient();
  if (status === "clear") {
    await supabase.from("applications").delete().eq("user_id", user.id).eq("post_id", postId);
  } else if (status === "applied" || status === "not_interested") {
    await supabase.from("applications").upsert({ user_id: user.id, post_id: postId, status });
  }
  revalidatePath("/", "layout");
}

export async function deleteAccount(form: FormData) {
  const user = await getUser();
  if (!user) redirect("/");
  if (String(form.get("confirm") ?? "").trim().toUpperCase() !== "DELETE") redirect("/profile?delete=confirm");
  const supabase = await createClient();
  await supabase.auth.signOut();
  await createAdminClient().auth.admin.deleteUser(user.id);
  redirect("/?deleted=1");
}
