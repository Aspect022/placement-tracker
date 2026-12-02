import { NextResponse, type NextRequest } from "next/server";
import { signInWithTelegram } from "@/lib/auth";

/**
 * LOCAL TESTING ONLY. The Telegram widget can't run on localhost, so `next dev` with
 * DEV_LOGIN=1 lets you sign in as a made-up Telegram user (negative id, so it can never be a
 * real member of anything). Production builds (NODE_ENV=production, incl. Vercel) always 404.
 */
export async function POST(request: NextRequest) {
  if (process.env.NODE_ENV !== "development" || process.env.DEV_LOGIN !== "1") {
    return new NextResponse("Not found", { status: 404 });
  }
  const form = await request.formData();
  const n = Math.abs(Math.trunc(Number(form.get("n") ?? 1))) || 1;
  await signInWithTelegram({
    id: -n,
    first_name: "Test",
    last_name: `Student ${n}`,
    username: undefined,
    auth_date: Math.floor(Date.now() / 1000),
  });
  return NextResponse.redirect(new URL("/feed", request.url), { status: 303 });
}
