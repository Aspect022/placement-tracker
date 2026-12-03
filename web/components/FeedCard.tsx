import Link from "next/link";
import { card, Dot, Monogram } from "@/components/ui";
import { criteriaSummary } from "@/lib/criteria-text";
import type { FeedItem } from "@/lib/data";
import { deadlineLabel, timeAgo } from "@/lib/format";

const KIND_LABEL: Record<string, string> = {
  result: "Result",
  update: "Update",
  announcement: "Notice",
  unsorted: "Unsorted",
};

export function StatusLine({ item }: { item: FeedItem }) {
  const e = item.evaluation;
  if (item.kind !== "opportunity") return null;
  const line = (tone: "green" | "red" | "muted", text: string) => (
    <p className={`flex gap-2 text-[14px] leading-5 ${tone === "red" ? "text-red" : tone === "green" ? "text-green" : "text-muted"}`}>
      <span className="flex h-5 items-center">
        <Dot tone={tone} />
      </span>
      <span>{text}</span>
    </p>
  );
  if (e.status === "ineligible")
    return line("red", `${e.reasons[0]}${e.reasons.length > 1 ? ` (+${e.reasons.length - 1} more)` : ""}`);
  if (e.status === "check") return line("muted", `Likely eligible. ${e.warnings[0]}`);
  return line("green", e.status === "open" ? "Open to all, no criteria stated" : "You're eligible");
}

export function DeadlinePill({ iso, now }: { iso: string | null; now: number }) {
  const dl = deadlineLabel(iso, now);
  if (!dl) return null;
  const tone =
    dl.tone === "soon"
      ? "border-line-strong bg-raised text-ink"
      : dl.tone === "later"
        ? "border-line text-muted"
        : "border-transparent text-faint";
  return <span className={`inline-flex h-7 shrink-0 items-center rounded-full border px-2.5 text-[12px] font-medium tabular ${tone}`}>{dl.text}</span>;
}

function CardBody({ item, now }: { item: FeedItem; now: number }) {
  const isDrive = item.kind === "opportunity";
  const name = item.company ?? item.title;
  const sub = [item.role, isDrive ? item.compensation : null, isDrive ? item.location : null].filter(Boolean).join(" · ");
  const summary = isDrive ? criteriaSummary(item) : "";

  return (
    <div className="flex gap-3.5">
      <Monogram name={name} />
      <div className="min-w-0 flex-1">
        <div className="flex items-start justify-between gap-3">
          <h3 className="min-w-0 pt-0.5 text-[16px] font-semibold leading-snug tracking-[-0.01em]">
            {!isDrive ? (
              <span className="mr-2 text-[11px] font-medium uppercase tracking-[0.08em] text-muted">{item.round_label ?? KIND_LABEL[item.kind]}</span>
            ) : null}
            {name}
          </h3>
          {isDrive ? <DeadlinePill iso={item.deadline} now={now} /> : null}
        </div>
        {sub ? <p className="mt-0.5 text-[14px] text-ink/80">{sub}</p> : null}
        {summary ? <p className="mt-1.5 text-[13px] leading-5 text-muted">{summary}</p> : null}
        {!isDrive ? <p className="mt-1 line-clamp-2 text-[14px] text-muted">{item.summary}</p> : null}

        {isDrive ? (
          <div className="mt-3">
            <StatusLine item={item} />
          </div>
        ) : null}

        <div className="mt-3 flex flex-wrap items-center gap-x-2 gap-y-1 text-[12px] text-faint">
          <span className="truncate">{item.tg_groups?.title ?? "Unknown group"}</span>
          <span aria-hidden>·</span>
          <span>{timeAgo(item.posted_at, now)}</span>
          {item.updates > 0 ? (
            <>
              <span aria-hidden>·</span>
              <span className="text-muted">
                {item.updates} update{item.updates === 1 ? "" : "s"}
              </span>
            </>
          ) : null}
          {item.application === "applied" ? (
            <>
              <span aria-hidden>·</span>
              <span className="font-medium text-green">Applied</span>
            </>
          ) : null}
        </div>
      </div>
    </div>
  );
}

export function FeedCard({ item, now }: { item: FeedItem; now: number }) {
  return (
    <Link href={`/post/${item.id}`} className={`${card} lift block p-4 sm:p-5`}>
      <CardBody item={item} now={now} />
    </Link>
  );
}

/** Same card, not clickable: used for the product preview on the landing page. */
export function StaticCard({ item, now }: { item: FeedItem; now: number }) {
  return (
    <div className={`${card} p-4 sm:p-5`}>
      <CardBody item={item} now={now} />
    </div>
  );
}
