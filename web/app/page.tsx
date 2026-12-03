import { redirect } from "next/navigation";
import { StaticCard } from "@/components/FeedCard";
import { TelegramLogin } from "@/components/TelegramLogin";
import { btnSecondary, card, Wordmark } from "@/components/ui";
import { getProfile } from "@/lib/data";
import { sampleFeed } from "@/lib/sample";

const ERRORS: Record<string, string> = {
  telegram: "Telegram couldn't confirm that login. Try again.",
  session: "Signed in with Telegram, but the session didn't start. Try again.",
};

const STEPS = [
  ["Log in with Telegram", "One tap. It also tells us which placement groups you're really in."],
  ["Add your marks once", "CGPA, 10th, 12th, branch, batch, backlogs. Change them any time."],
  ["Open the site, not the chats", "New drives land sorted, with the reason, the form and the documents."],
];

export default async function Home({ searchParams }: { searchParams: Promise<Record<string, string | undefined>> }) {
  const profile = await getProfile();
  if (profile) redirect(profile.onboarded_at ? "/feed" : "/onboarding");

  const sp = await searchParams;
  const bot = process.env.NEXT_PUBLIC_TELEGRAM_BOT_USERNAME;
  const devLogin = process.env.NODE_ENV === "development" && process.env.DEV_LOGIN === "1";
  const now = Date.now();
  const preview = sampleFeed(now);

  return (
    <main id="main" className="mx-auto flex min-h-dvh max-w-6xl flex-col px-5 sm:px-8">
      <header className="flex h-16 items-center">
        <Wordmark />
      </header>

      <section className="grid flex-1 items-center gap-12 py-10 lg:grid-cols-[1.05fr_1fr] lg:gap-16 lg:py-16">
        <div>
          <h1 className="max-w-xl text-[36px] font-semibold leading-[1.06] tracking-[-0.025em] sm:text-[52px]">
            Placement drives you can apply to, without reading every message.
          </h1>
          <p className="mt-5 max-w-lg text-[17px] leading-relaxed text-muted">
            Every post from your college Telegram groups, checked against your CGPA, branch and batch. Each drive says{" "}
            <span className="text-green">eligible</span> or <span className="text-red">not eligible</span>, and why.
          </p>

          <div className="mt-9">
            {sp.error && ERRORS[sp.error] ? <p className="mb-4 text-[14px] text-red">{ERRORS[sp.error]}</p> : null}
            {sp.deleted ? <p className="mb-4 text-[14px] text-muted">Your account and data were deleted.</p> : null}
            {bot ? (
              <TelegramLogin bot={bot} />
            ) : (
              <p className={`${card} max-w-md px-4 py-3 text-[14px] text-muted`}>
                Telegram login isn&apos;t switched on yet. The site admin still needs to add the login bot.
              </p>
            )}
            <p className="mt-4 max-w-sm text-[13px] leading-relaxed text-faint">
              Telegram shares only your name and username. No phone number, no messages.
            </p>
          </div>

          {devLogin ? (
            <form action="/api/auth/dev" method="post" className={`${card} mt-8 flex max-w-md flex-wrap items-center gap-3 p-4`}>
              <p className="w-full text-[13px] text-muted">Local testing only (DEV_LOGIN=1): sign in as a made-up student.</p>
              <label htmlFor="n" className="sr-only">
                Test student number
              </label>
              <input id="n" name="n" type="number" min={1} defaultValue={1} className="min-h-11 w-20 rounded-[var(--radius-control)] border border-line bg-bg px-3 tabular" />
              <button className={btnSecondary}>Sign in as test student</button>
            </form>
          ) : null}
        </div>

        <div aria-label="What your feed looks like" className="relative">
          <div className="pointer-events-none absolute -inset-x-6 -inset-y-8 rounded-[28px] border border-line/60 bg-surface/30" aria-hidden />
          <div className="relative space-y-3">
            <p className="flex items-center justify-between px-1 text-[13px] text-muted">
              <span>
                <span className="font-medium text-ink">2 drives</span> open for you
              </span>
              <span className="tabular">1 closes today</span>
            </p>
            {preview.map((item) => (
              <StaticCard key={item.id} item={item} now={now} />
            ))}
          </div>
        </div>
      </section>

      <footer className="grid gap-6 border-t border-line py-8 sm:grid-cols-3">
        {STEPS.map(([title, text], i) => (
          <div key={title} className="flex gap-3">
            <span className="flex size-6 shrink-0 items-center justify-center rounded-full border border-line text-[12px] text-muted tabular">{i + 1}</span>
            <p className="text-[14px] leading-relaxed text-muted">
              <span className="block font-medium text-ink">{title}</span>
              {text}
            </p>
          </div>
        ))}
      </footer>
    </main>
  );
}
