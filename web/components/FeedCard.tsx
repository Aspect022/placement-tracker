import Link from "next/link";
import { card, Dot } from "@/components/ui";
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
  return line("green", e.status === "open" ? "Open to all (no criteria stated)" : "You're eligible");
}

export function FeedCard({ item, now }: { item: FeedItem; now: number }) {
  const dl = item.kind === "opportunity" ? deadlineLabel(item.deadline, now) : null;
  const summary = item.kind === "opportunity" ? criteriaSummary(item) : "";
  const heading = item.company ? (item.role ? `${item.company} · ${item.role}` : item.company) : item.title;

  return (
    <Link href={`/post/${item.id}`} className={`${card} lift block p-4 sm:p-5`}>
      <div className="flex items-start justify-between gap-4">
        <h3 className="min-w-0 text-[16px] font-semibold leading-snug tracking-[-0.01em]">
          {item.kind !== "opportunity" ? (
            <span className="mr-2 text-[12px] font-medium uppercase tracking-[0.08em] text-muted">{item.round_label ?? KIND_LABEL[item.kind]}</span>
          ) : null}
          {heading}
        </h3>
        {dl ? (
          <span className={`shrink-0 text-[13px] tabular ${dl.tone === "soon" ? "text-ink" : "text-muted"}`}>{dl.text}</span>
        ) : null}
      </div>

      {summary ? <p className="mt-1.5 text-[14px] text-muted">{summary}</p> : null}
      {item.kind !== "opportunity" ? <p className="mt-1.5 line-clamp-2 text-[14px] text-muted">{item.summary}</p> : null}
      {item.compensation && item.kind === "opportunity" ? <p className="mt-1 text-[14px] text-muted">{item.compensation}</p> : null}

      <div className="mt-3">
        <StatusLine item={item} />
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-[12px] text-faint">
        <span>{item.tg_groups?.title ?? "Unknown group"}</span>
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
            <span className="text-green">Applied</span>
          </>
        ) : null}
      </div>
    </Link>
  );
}
