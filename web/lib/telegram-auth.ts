import { createHash, createHmac, timingSafeEqual } from "node:crypto";

/** Verified fields from the Telegram Login Widget. */
export interface TelegramUser {
  id: number;
  first_name: string;
  last_name?: string;
  username?: string;
  photo_url?: string;
  auth_date: number;
}

const FIELDS = ["id", "first_name", "last_name", "username", "photo_url", "auth_date"] as const;
export const MAX_AGE_SECONDS = 24 * 60 * 60;

/**
 * Checks the widget signature (https://core.telegram.org/widgets/login#checking-authorization):
 * data_check_string = every received field except hash, sorted by key, "key=value" joined by "\n";
 * secret = SHA256(bot_token); valid if hex(HMAC_SHA256(secret, data_check_string)) == hash.
 * Returns the user, or null if the signature is wrong, a field is missing, or it's older than 24 h.
 */
export function verifyTelegramLogin(
  params: Record<string, string | undefined>,
  botToken: string,
  nowSeconds: number = Math.floor(Date.now() / 1000),
): TelegramUser | null {
  const hash = params.hash;
  if (!botToken || !hash || !/^[0-9a-f]{64}$/i.test(hash)) return null;

  const entries = Object.entries(params)
    .filter(([k, v]) => k !== "hash" && v !== undefined && (FIELDS as readonly string[]).includes(k))
    .sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0));
  const dataCheckString = entries.map(([k, v]) => `${k}=${v}`).join("\n");

  const secret = createHash("sha256").update(botToken).digest();
  const expected = createHmac("sha256", secret).update(dataCheckString).digest();
  const given = Buffer.from(hash, "hex");
  if (given.length !== expected.length || !timingSafeEqual(given, expected)) return null;

  const id = Number(params.id);
  const authDate = Number(params.auth_date);
  if (!Number.isSafeInteger(id) || id <= 0 || !Number.isFinite(authDate)) return null;
  if (nowSeconds - authDate > MAX_AGE_SECONDS || authDate - nowSeconds > 60) return null;

  return {
    id,
    first_name: params.first_name ?? "",
    last_name: params.last_name,
    username: params.username,
    photo_url: params.photo_url,
    auth_date: authDate,
  };
}

/** Test helper: sign a payload the way Telegram does. */
export function signTelegramPayload(fields: Record<string, string>, botToken: string): string {
  const dcs = Object.keys(fields)
    .sort()
    .map((k) => `${k}=${fields[k]}`)
    .join("\n");
  const secret = createHash("sha256").update(botToken).digest();
  return createHmac("sha256", secret).update(dcs).digest("hex");
}
