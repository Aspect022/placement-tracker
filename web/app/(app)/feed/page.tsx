import type { Metadata } from "next";
import Link from "next/link";
import { FeedCard } from "@/components/FeedCard";
import { btnPrimary, Empty, input, SectionTitle } from "@/components/ui";
import { getFeed, getGroups, requireStudent, type FeedItem } from "@/lib/data";
import { deadlineLabel } from "@/lib/format";

export const metadata: Metadata = { title: "Drives" };

const TABS = [
  { id: "eligible", label: "Eligible" },
  { id: "ineligible", label: "Not eligible" },
  { id: "applied", label: "Applied" },
  { id: "updates", label: "Updates" },
  { id: "unsorted", label: "Unsorted" },
] as const;
type Tab = (typeof TABS)[number]["id"];

const CLOSED_AFTER_MS = 2 * 24 * 3600 * 1000;

function bucket(items: FeedItem[], now: number) {
  const opp = items.filter((i) => i.kind === "opportunity");
  const live = (i: FeedItem) => !i.deadline || new Date(i.deadline).getTime() + CLOSED_AFTER_MS > now;
  const byDeadline = (a: FeedItem, b: FeedItem) => {
    const ta = a.deadline ? new Date(a.deadline).getTime() : Number.POSITIVE_INFINITY;
    const tb = b.deadline ? new Date(b.deadline).getTime() : Number.POSITIVE_INFINITY;
    const aOpen = ta >= now, bOpen = tb >= now;
    if (aOpen !== bOpen) return aOpen ? -1 : 1;
    if (ta !== tb) return ta - tb;
    return new Date(b.posted_at).getTime() - new Date(a.posted_at).getTime();
  };
  const eligibleAll = opp.filter((i) => i.evaluation.status !== "ineligible" && !i.application);
  return {
    eligible: eligibleAll.filter(live).sort(byDeadline),
    closed: eligibleAll.filter((i) => !live(i)),
    ineligible: opp.filter((i) => i.evaluation.status === "ineligible" && !i.application),
    applied: items.filter((i) => i.application === "applied"),
    updates: items.filter((i) => i.kind === "update" || i.kind === "result" || i.kind === "announcement"),
    unsorted: items.filter((i) => i.kind === "unsorted"),
  };
}

function matches(i: FeedItem, q: string) {
  if (!q) return true;
  const hay = [i.company, i.role, i.title, i.summary, i.location, i.tg_groups?.title].filter(Boolean).join(" ").toLowerCase();
  return q
    .toLowerCase()
    .split(/\s+/)
    .every((w) => hay.includes(w));
}

export default async function FeedPage({ searchParams }: { searchParams: Promise<{ tab?: string; q?: string; g?: string }> }) {
  const profile = await requireStudent();
  const sp = await searchParams;
  const tab: Tab = (TABS.find((t) => t.id === sp.tab)?.id ?? "eligible") as Tab;
  const q = (sp.q ?? "").trim().slice(0, 80);
  const [all, groups] = await Promise.all([getFeed(profile), getGroups()]);
  const now = Date.now();
  const joinedGroups = groups.filter((g) => g.subscribed);
  const g = joinedGroups.find((x) => x.slug === sp.g) ?? null;
  const items = all.filter((i) => (!g || i.group_id === g.id) && matches(i, q));
  const b = bucket(items, now);
  const joined = joinedGroups.length;

  const href = (next: { tab?: Tab; g?: string | null; q?: string }) => {
    const p = new URLSearchParams();
    const t = next.tab ?? tab;
    if (t !== "eligible") p.set("tab", t);
    const gs = next.g === undefined ? g?.slug : next.g;
    if (gs) p.set("g", gs);
    const qs = next.q ?? q;
    if (qs) p.set("q", qs);
    const s = p.toString();
    return s ? `/feed?${s}` : "/feed";
  };

  if (joined === 0) {
    return (
      <Empty title="Pick your placement groups first">
        <p>Drives appear here once you&apos;ve joined at least one of your Telegram groups.</p>
        <Link href="/groups" className={`${btnPrimary} mt-5`}>
          Choose groups
        </Link>
      </Empty>
    );
  }

  const list: FeedItem[] = tab === "eligible" ? b.eligible : b[tab];
  const counts: Record<Tab, number> = {
    eligible: b.eligible.length,
    ineligible: b.ineligible.length,
    applied: b.applied.length,
    updates: b.updates.length,
    unsorted: b.unsorted.length,
  };

  const closingToday = b.eligible.filter((i) => deadlineLabel(i.deadline, now)?.text.startsWith("Closes today")).length;
  const firstName = profile.full_name?.split(" ")[0];

  return (
    <div>
      <div className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          {q ? (
            <>
              <p className="text-[14px] text-muted">
                Search ·{" "}
                <Link href={href({ q: "" })} className="underline decoration-line-strong underline-offset-4 hover:text-ink">
                  clear
                </Link>
              </p>
              <h1 className="mt-1 text-[24px] font-semibold tracking-[-0.02em] tabular sm:text-[28px]">
                {items.length} result{items.length === 1 ? "" : "s"} for “{q}”
              </h1>
            </>
          ) : (
            <>
              <p className="text-[14px] text-muted">{firstName ? `Hi ${firstName}` : "Your drives"}</p>
              <h1 className="mt-1 text-[24px] font-semibold tracking-[-0.02em] tabular sm:text-[28px]">
                {b.eligible.length === 0 ? "Nothing open for you right now" : `${b.eligible.length} drive${b.eligible.length === 1 ? "" : "s"} open for you`}
              </h1>
              {closingToday ? <p className="mt-1 text-[14px] text-ink/80">{closingToday} closing today</p> : null}
            </>
          )}
        </div>
        <form action="/feed" role="search" className="w-full sm:w-64">
          {tab !== "eligible" ? <input type="hidden" name="tab" value={tab} /> : null}
          {g ? <input type="hidden" name="g" value={g.slug} /> : null}
          <label htmlFor="q" className="sr-only">
            Search drives
          </label>
          <input id="q" name="q" type="search" defaultValue={q} placeholder="Search company or role" className={input} />
        </form>
      </div>

      {joinedGroups.length > 1 ? (
        <div className="-mx-5 mb-4 flex gap-2 overflow-x-auto px-5 [scrollbar-width:none] sm:mx-0 sm:px-0 [&::-webkit-scrollbar]:hidden">
          {[{ slug: null as string | null, title: "All groups" }, ...joinedGroups.map((x) => ({ slug: x.slug as string | null, title: x.title }))].map((x) => {
            const on = (g?.slug ?? null) === x.slug;
            return (
              <Link
                key={x.slug ?? "all"}
                href={href({ g: x.slug })}
                aria-current={on ? "true" : undefined}
                className={`press inline-flex min-h-9 shrink-0 items-center rounded-full border px-3.5 text-[13px] font-medium ${
                  on ? "border-ink bg-ink text-bg" : "border-line text-muted hover:border-line-strong hover:text-ink"
                }`}
              >
                {x.title}
              </Link>
            );
          })}
        </div>
      ) : null}

      <nav aria-label="Sections" className="-mx-5 mb-5 overflow-x-auto px-5 [scrollbar-width:none] sm:mx-0 sm:px-0 [&::-webkit-scrollbar]:hidden">
        <ul className="flex min-w-max gap-1 border-b border-line">
          {TABS.map((t) => {
            const on = t.id === tab;
            return (
              <li key={t.id}>
                <Link
                  href={href({ tab: t.id })}
                  aria-current={on ? "page" : undefined}
                  className={`-mb-px flex min-h-11 items-center gap-2 border-b-2 px-3 text-[14px] font-medium ${
                    on ? "border-green text-ink" : "border-transparent text-muted hover:text-ink"
                  }`}
                >
                  {t.label}
                  <span className={`tabular text-[12px] ${on ? "text-muted" : "text-faint"}`}>{counts[t.id]}</span>
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>

      {list.length === 0 ? (
        <Empty
          title={
            q
              ? `No drives match “${q}” here`
              : {
              eligible: "Nothing open for you right now",
              ineligible: "Nothing here",
              applied: "You haven't marked any drive as applied",
              updates: "No updates yet",
              unsorted: "Nothing unsorted",
            }[tab]
          }
        >
          {q && TABS.some((t) => t.id !== tab && counts[t.id] > 0) ? (
            <p>
              Found in{" "}
              {TABS.filter((t) => t.id !== tab && counts[t.id] > 0).map((t, i, arr) => (
                <span key={t.id}>
                  <Link href={href({ tab: t.id })} className="text-ink underline decoration-line-strong underline-offset-4">
                    {t.label} ({counts[t.id]})
                  </Link>
                  {i < arr.length - 1 ? ", " : ""}
                </span>
              ))}
              .
            </p>
          ) : null}
          {tab === "applied" && !q ? <p>Open a drive and press “I applied” to keep track of it here.</p> : null}
          {tab === "unsorted" ? <p>Messages the rules couldn&apos;t read with confidence land here, so nothing is lost.</p> : null}
        </Empty>
      ) : (
        <ul className="space-y-3">
          {list.map((i) => (
            <li key={i.id}>
              <FeedCard item={i} now={now} />
            </li>
          ))}
        </ul>
      )}

      {tab === "eligible" && b.closed.length > 0 ? (
        <details className="mt-8">
          <summary className="cursor-pointer list-none">
            <SectionTitle aside={<span className="text-[13px] text-faint tabular">{b.closed.length}</span>}>Closed</SectionTitle>
          </summary>
          <ul className="space-y-3 opacity-70">
            {b.closed.map((i) => (
              <li key={i.id}>
                <FeedCard item={i} now={now} />
              </li>
            ))}
          </ul>
        </details>
      ) : null}
    </div>
  );
}
