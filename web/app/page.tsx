import { redirect } from "next/navigation";
import { TelegramLogin } from "@/components/TelegramLogin";
import { btnSecondary, card, Wordmark } from "@/components/ui";
import { getProfile } from "@/lib/data";

const ERRORS: Record<string, string> = {
  telegram: "Telegram couldn't confirm that login. Try again.",
  session: "Signed in with Telegram, but the session didn't start. Try again.",
};

export default async function Home({ searchParams }: { searchParams: Promise<Record<string, string | undefined>> }) {
  const profile = await getProfile();
  if (profile) redirect(profile.onboarded_at ? "/feed" : "/onboarding");

  const sp = await searchParams;
  const bot = process.env.NEXT_PUBLIC_TELEGRAM_BOT_USERNAME;
  const devLogin = process.env.NODE_ENV === "development" && process.env.DEV_LOGIN === "1";

  return (
    <main id="main" className="mx-auto flex min-h-dvh max-w-xl flex-col px-5 py-8 sm:px-6">
      <Wordmark />

      <section className="flex flex-1 flex-col justify-center py-14">
        <h1 className="text-[34px] font-semibold leading-[1.1] tracking-[-0.02em] sm:text-[44px]">
          Every placement drive from your Telegram groups, sorted by whether you can apply.
        </h1>
        <p className="mt-5 max-w-md text-[17px] leading-relaxed text-muted">
          Set your CGPA, branch and batch once. Each new drive shows <span className="text-green">eligible</span> or{" "}
          <span className="text-red">not eligible</span>, with the exact reason, the form link and the documents.
        </p>

        <div className="mt-9">
          {sp.error && ERRORS[sp.error] ? <p className="mb-4 text-[14px] text-red">{ERRORS[sp.error]}</p> : null}
          {sp.deleted ? <p className="mb-4 text-[14px] text-muted">Your account and data were deleted.</p> : null}
          {bot ? (
            <TelegramLogin bot={bot} />
          ) : (
            <p className="text-[14px] text-muted">
              Telegram login isn&apos;t set up yet (NEXT_PUBLIC_TELEGRAM_BOT_USERNAME is empty).
            </p>
          )}
          <p className="mt-4 max-w-sm text-[13px] text-faint">
            Telegram only shares your name and username. It&apos;s used to show the groups you&apos;re actually in.
          </p>
        </div>

        {devLogin ? (
          <form action="/api/auth/dev" method="post" className={`${card} mt-10 flex flex-wrap items-center gap-3 p-4`}>
            <p className="w-full text-[13px] text-muted">Local testing only (DEV_LOGIN=1): sign in as a made-up student.</p>
            <label htmlFor="n" className="sr-only">
              Test student number
            </label>
            <input id="n" name="n" type="number" min={1} defaultValue={1} className="min-h-11 w-20 rounded-[var(--radius-control)] border border-line bg-bg px-3 tabular" />
            <button className={btnSecondary}>Sign in as test student</button>
          </form>
        ) : null}
      </section>

      <footer className="grid gap-4 border-t border-line pt-6 text-[14px] text-muted sm:grid-cols-3">
        <p>
          <span className="block font-medium text-ink">Synced every 30 min</span>
          From the placement groups, by a read-only account.
        </p>
        <p>
          <span className="block font-medium text-ink">Members only</span>
          You only see groups your Telegram account is in.
        </p>
        <p>
          <span className="block font-medium text-ink">Open source</span>
          No ads, no tracking.
        </p>
      </footer>
    </main>
  );
}
