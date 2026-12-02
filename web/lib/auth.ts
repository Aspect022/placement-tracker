import "server-only";
import { createAdminClient } from "@/lib/supabase/admin";
import { createClient } from "@/lib/supabase/server";
import type { TelegramUser } from "@/lib/telegram-auth";

/**
 * Sign the browser in as the Supabase user for a VERIFIED Telegram id, creating it on first login.
 * Only call this with a TelegramUser returned by verifyTelegramLogin() (or the dev-only route).
 *
 * The account has a synthetic, undeliverable email; no email is ever sent. A one-time magic-link
 * token is minted with the service role and immediately exchanged on the server, which sets the
 * session cookies.
 */
export async function signInWithTelegram(tg: TelegramUser): Promise<void> {
  const admin = createAdminClient();
  const email = `tg-${tg.id}@telegram.invalid`.replace("tg--", "tg-neg-");
  const name = [tg.first_name, tg.last_name].filter(Boolean).join(" ").trim() || null;
  const appMeta = {
    telegram_id: tg.id,
    telegram_username: tg.username ?? null,
    telegram_name: name,
  };

  const { data: existing } = await admin
    .from("profiles")
    .select("user_id")
    .eq("telegram_user_id", tg.id)
    .maybeSingle();

  let userId = existing?.user_id as string | undefined;
  if (!userId) {
    const { data, error } = await admin.auth.admin.createUser({
      email,
      email_confirm: true,
      app_metadata: appMeta,
    });
    if (error || !data.user) {
      // Already created (e.g. a double click): look the account up by its email instead.
      const { data: link } = await admin.auth.admin.generateLink({ type: "magiclink", email });
      userId = link?.user?.id;
      if (!userId) throw new Error("could not create the account");
    } else {
      userId = data.user.id;
    }
  }

  // The signup trigger copies app metadata into the profile; this also refreshes it on every login.
  const { error: profileError } = await admin
    .from("profiles")
    .update({
      telegram_user_id: tg.id,
      telegram_username: tg.username ?? null,
      telegram_name: name,
      telegram_linked_at: new Date().toISOString(),
    })
    .eq("user_id", userId);
  if (profileError) throw new Error("could not update the profile");

  const { data: user } = await admin.auth.admin.getUserById(userId);
  const loginEmail = user.user?.email ?? email;
  const { data: link, error: linkError } = await admin.auth.admin.generateLink({
    type: "magiclink",
    email: loginEmail,
  });
  if (linkError || !link.properties?.hashed_token) throw new Error("could not start a session");

  const supabase = await createClient();
  const { error: otpError } = await supabase.auth.verifyOtp({
    type: "magiclink",
    token_hash: link.properties.hashed_token,
  });
  if (otpError) throw new Error("could not start a session");
}
