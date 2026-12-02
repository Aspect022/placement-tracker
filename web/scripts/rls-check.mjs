// Security check against a real Supabase project (PLAN.md §21 Phase 3 "done when").
// Creates two throwaway Telegram-verified accounts and a members-only test group, checks what each
// account can and can't do through the public API, then deletes everything it created.
//
//   node --env-file=.env.local scripts/rls-check.mjs
import { createClient } from "@supabase/supabase-js";

const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
const anon = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
const service = process.env.SUPABASE_SERVICE_ROLE_KEY;
if (!url || !anon || !service) throw new Error("Supabase env vars missing (see web/.env.example)");

const admin = createClient(url, service, { auth: { persistSession: false } });
const G = -999000000099; // test group id, never a real Telegram chat
let failures = 0;
const check = (name, ok, detail = "") => {
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${ok || !detail ? "" : `  -> ${detail}`}`);
  if (!ok) failures++;
};

async function student(tgId) {
  const email = `tg-neg-${Math.abs(tgId)}-rlscheck@telegram.invalid`;
  const { data, error } = await admin.auth.admin.createUser({
    email,
    email_confirm: true,
    app_metadata: { telegram_id: tgId, telegram_name: "RLS check" },
  });
  if (error) throw error;
  await admin.from("profiles").update({ telegram_user_id: tgId }).eq("user_id", data.user.id);
  const { data: link } = await admin.auth.admin.generateLink({ type: "magiclink", email });
  const client = createClient(url, anon, { auth: { persistSession: false } });
  const { error: e2 } = await client.auth.verifyOtp({ type: "magiclink", token_hash: link.properties.hashed_token });
  if (e2) throw e2;
  return { id: data.user.id, client };
}

const created = [];
try {
  await admin.from("tg_groups").insert({
    id: G, slug: "rls-check", title: "RLS check (temporary)", chat_kind: "supergroup",
    require_membership: true, members_visible: true,
  });
  await admin.from("tg_messages").insert({ group_id: G, message_id: 1, posted_at: new Date().toISOString(), text: "secret drive" });
  const { data: post } = await admin
    .from("posts")
    .insert({ group_id: G, message_id: 1, kind: "opportunity", title: "Secret", posted_at: new Date().toISOString() })
    .select("id")
    .single();
  await admin.rpc("replace_group_members", { gid: G, member_ids: [-910001] });

  const member = await student(-910001);
  const outsider = await student(-910002);
  created.push(member.id, outsider.id);

  // member
  const { data: j1 } = await member.client.rpc("join_group", { gid: G });
  check("member can join a members-only group", j1 === "joined", j1);
  const { data: p1 } = await member.client.from("posts").select("id").eq("group_id", G);
  check("member sees the group's posts", p1?.length === 1, JSON.stringify(p1));

  // outsider
  const { data: j2 } = await outsider.client.rpc("join_group", { gid: G });
  check("non-member is refused by join_group", j2 === "not_member", j2);
  const { data: p2 } = await outsider.client.from("posts").select("id").eq("group_id", G);
  check("non-member sees no posts", (p2 ?? []).length === 0, JSON.stringify(p2));
  const { data: m2 } = await outsider.client.from("tg_messages").select("text").eq("group_id", G);
  check("non-member sees no raw messages", (m2 ?? []).length === 0);
  const { error: s2 } = await outsider.client.from("subscriptions").insert({ user_id: outsider.id, group_id: G, via: "open" });
  check("non-member can't insert a subscription directly", !!s2);
  const { data: d2 } = await outsider.client.from("posts").select("id").eq("id", post.id);
  check("non-member can't open the post by id", (d2 ?? []).length === 0);

  // private tables and server-only columns
  const { data: mem } = await outsider.client.from("tg_group_members").select("*");
  check("member lists are not readable", (mem ?? []).length === 0);
  const { error: tgErr } = await outsider.client.from("profiles").update({ telegram_user_id: -910001 }).eq("user_id", outsider.id);
  check("a student can't change their Telegram id", !!tgErr);
  const { data: others } = await outsider.client.from("profiles").select("user_id").neq("user_id", outsider.id);
  check("a student can't read other profiles", (others ?? []).length === 0);
  const { error: rpcErr } = await outsider.client.rpc("replace_group_members", { gid: G, member_ids: [-910002] });
  check("students can't replace member lists", !!rpcErr);
  const { error: codeErr } = await outsider.client.rpc("set_group_access_code", { gid: G, code: "HACKME1" });
  check("students can't set access codes", !!codeErr);

  // leaving the Telegram group removes access at the next member sync
  await admin.rpc("replace_group_members", { gid: G, member_ids: [] });
  const { data: p3 } = await member.client.from("posts").select("id").eq("group_id", G);
  check("a student who left the Telegram group loses access", (p3 ?? []).length === 0);

  // anonymous visitors
  const visitor = createClient(url, anon, { auth: { persistSession: false } });
  const { data: v1 } = await visitor.from("tg_groups").select("id");
  check("signed-out visitors can't list groups", (v1 ?? []).length === 0);
} finally {
  await admin.from("tg_groups").delete().eq("id", G);
  for (const id of created) await admin.auth.admin.deleteUser(id);
}
console.log(failures ? `\n${failures} check(s) FAILED` : "\nAll security checks passed.");
process.exit(failures ? 1 : 0);
