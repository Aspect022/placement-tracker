import { NextResponse, type NextRequest } from "next/server";
import { signInWithTelegram } from "@/lib/auth";
import { verifyTelegramLogin } from "@/lib/telegram-auth";

/** The Telegram Login Widget redirects here (data-auth-url) with the signed user fields. */
export async function GET(request: NextRequest) {
  const params = Object.fromEntries(request.nextUrl.searchParams.entries());
  const user = verifyTelegramLogin(params, process.env.TELEGRAM_BOT_TOKEN ?? "");
  const home = new URL("/", request.url);

  if (!user) {
    home.searchParams.set("error", "telegram");
    return NextResponse.redirect(home);
  }
  try {
    await signInWithTelegram(user);
  } catch {
    home.searchParams.set("error", "session");
    return NextResponse.redirect(home);
  }
  return NextResponse.redirect(new URL("/feed", request.url));
}
