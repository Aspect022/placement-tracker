import type { Metadata } from "next";
import Link from "next/link";
import { FeedCard } from "@/components/FeedCard";
import { btnPrimary, Empty, SectionTitle } from "@/components/ui";
import { getFeed, getGroups, requireStudent, type FeedItem } from "@/lib/data";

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

export default async function FeedPage({ searchParams }: { searchParams: Promise<{ tab?: string }> }) {
  const profile = await requireStudent();
  const sp = await searchParams;
  const tab: Tab = (TABS.find((t) => t.id === sp.tab)?.id ?? "eligible") as Tab;
  const [items, groups] = await Promise.all([getFeed(profile), getGroups()]);
  const now = Date.now();
  const b = bucket(items, now);
  const joined = groups.filter((g) => g.subscribed).length;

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

  return (
    <div>
      <nav aria-label="Sections" className="-mx-5 mb-5 overflow-x-auto px-5 [scrollbar-width:none] sm:mx-0 sm:px-0 [&::-webkit-scrollbar]:hidden">
        <ul className="flex min-w-max gap-1 border-b border-line">
          {TABS.map((t) => {
            const on = t.id === tab;
            return (
              <li key={t.id}>
                <Link
                  href={t.id === "eligible" ? "/feed" : `/feed?tab=${t.id}`}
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
            {
              eligible: "Nothing open for you right now",
              ineligible: "Nothing here",
              applied: "You haven't marked any drive as applied",
              updates: "No updates yet",
              unsorted: "Nothing unsorted",
            }[tab]
          }
        >
          {tab === "applied" ? <p>Open a drive and press “I applied” to keep track of it here.</p> : null}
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
