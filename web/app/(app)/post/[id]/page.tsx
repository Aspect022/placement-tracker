import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ApplyActions } from "@/components/ApplyActions";
import { DeadlinePill } from "@/components/FeedCard";
import { btnQuiet, card, Dot, Monogram, SectionTitle } from "@/components/ui";
import { getPostDetail, requireStudent } from "@/lib/data";
import type { Check } from "@/lib/eligibility";
import { fileSize, shortDate, timeAgo } from "@/lib/format";

export const metadata: Metadata = { title: "Drive" };

const RESULT_TEXT: Record<Check["result"], { label: string; tone: "green" | "red" | "muted" }> = {
  pass: { label: "Meets", tone: "green" },
  fail: { label: "Doesn't meet", tone: "red" },
  missing: { label: "Add to profile", tone: "muted" },
  manual: { label: "Check yourself", tone: "muted" },
};

const SKIPPED: Record<string, string> = {
  too_large: "Too large to copy; open it in Telegram",
  video: "Video; open it in Telegram",
  download_failed: "Couldn't copy; open it in Telegram",
};

export default async function PostPage({ params }: { params: Promise<{ id: string }> }) {
  const profile = await requireStudent();
  const { id } = await params;
  const detail = Number.isSafeInteger(Number(id)) ? await getPostDetail(Number(id), profile) : null;
  if (!detail) notFound();
  const { post, evaluation: e, message, files, children, alsoIn, application } = detail;

  const name = post.company ?? post.title;
  const sub = [post.role, post.compensation, post.location].filter(Boolean).join(" · ");
  const now = Date.now();
  const applyLinks = post.links.filter((l) => l.label.startsWith("Apply"));
  const otherLinks = post.links.filter((l) => !l.label.startsWith("Apply"));
  const isDrive = post.kind === "opportunity";

  const verdict =
    e.status === "ineligible"
      ? { text: "You're not eligible", tone: "red" as const }
      : e.status === "check"
        ? { text: "Likely eligible, check the points below", tone: "muted" as const }
        : e.status === "open"
          ? { text: "Open to all, no criteria stated", tone: "green" as const }
          : { text: "You're eligible", tone: "green" as const };

  return (
    <article className={isDrive || applyLinks.length ? "pb-28 sm:pb-6" : "pb-6"}>
      <Link href="/feed" className={`${btnQuiet} -ml-3`}>
        <span aria-hidden>←</span> Drives
      </Link>

      <header className="mt-3 flex gap-4">
        <Monogram name={name} size="lg" />
        <div className="min-w-0">
          {!isDrive ? (
            <p className="text-[12px] font-medium uppercase tracking-[0.08em] text-muted">{post.round_label ?? post.kind}</p>
          ) : null}
          <h1 className="text-[26px] font-semibold leading-tight tracking-[-0.02em] sm:text-[30px]">{name}</h1>
          {sub ? <p className="mt-1 text-[16px] text-ink/80">{sub}</p> : null}
          <p className="mt-2 text-[13px] text-faint">
            {post.tg_groups?.title} · {shortDate(post.posted_at)}
            {alsoIn.length ? ` · also in ${alsoIn.join(", ")}` : ""}
          </p>
        </div>
      </header>

      {isDrive ? (
        <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-y border-line py-4">
          <p className={`flex items-center gap-2 text-[16px] font-medium ${verdict.tone === "red" ? "text-red" : verdict.tone === "green" ? "text-green" : "text-ink"}`}>
            <Dot tone={verdict.tone} />
            {verdict.text}
          </p>
          <DeadlinePill iso={post.deadline} now={now} />
        </div>
      ) : null}

      {isDrive || applyLinks.length ? (
        <>
          <div className="mt-5 hidden sm:block">
            <ApplyActions postId={post.id} status={application} applyLinks={applyLinks} telegramLink={message?.link ?? null} isDrive={isDrive} />
          </div>
          <div className="fixed inset-x-0 bottom-[calc(3.5rem+env(safe-area-inset-bottom))] z-20 border-t border-line bg-bg/95 px-5 py-3 backdrop-blur-md sm:hidden">
            <ApplyActions postId={post.id} status={application} applyLinks={applyLinks} telegramLink={null} isDrive={isDrive} compact />
          </div>
        </>
      ) : null}

      {isDrive && e.checks.length ? (
        <section className="mt-9">
          <SectionTitle>Eligibility</SectionTitle>
          <ul className={`${card} divide-y divide-line`}>
            {e.checks.map((c) => {
              const r = RESULT_TEXT[c.result];
              return (
                <li key={c.key} className="grid grid-cols-[1fr_auto] gap-x-4 gap-y-1 px-4 py-3 sm:grid-cols-[9rem_1fr_auto]">
                  <span className="text-[14px] font-medium">{c.label}</span>
                  <span className="col-span-2 row-start-2 text-[14px] text-muted sm:col-span-1 sm:row-start-auto">
                    {c.requirement}
                    <span className="text-faint"> · you: {c.yours}</span>
                  </span>
                  <span className={`row-start-1 col-start-2 flex items-center gap-2 justify-self-end text-[13px] sm:col-start-3 ${r.tone === "red" ? "text-red" : r.tone === "green" ? "text-green" : "text-muted"}`}>
                    <Dot tone={r.tone} />
                    {r.label}
                  </span>
                </li>
              );
            })}
          </ul>
          {e.checks.some((c) => c.result === "missing") ? (
            <p className="mt-2 text-[13px] text-muted">
              <Link href="/profile" className="underline decoration-line-strong underline-offset-4 hover:text-ink">
                Complete your profile
              </Link>{" "}
              to check everything.
            </p>
          ) : null}
        </section>
      ) : null}

      {post.compensation || post.location || post.round_label ? (
        <section className="mt-9">
          <SectionTitle>Details</SectionTitle>
          <dl className={`${card} divide-y divide-line`}>
            {[
              ["Pay", post.compensation],
              ["Location", post.location],
              ["Round", post.round_label],
            ]
              .filter(([, v]) => v)
              .map(([k, v]) => (
                <div key={k} className="flex justify-between gap-4 px-4 py-3 text-[14px]">
                  <dt className="text-muted">{k}</dt>
                  <dd className="text-right">{v}</dd>
                </div>
              ))}
          </dl>
        </section>
      ) : null}

      {files.length || otherLinks.length ? (
        <section className="mt-9">
          <SectionTitle>Documents and links</SectionTitle>
          <ul className={`${card} divide-y divide-line`}>
            {files.map((f) => (
              <li key={f.id}>
                {f.storage_path ? (
                  <a href={`/api/files/${f.id}`} target="_blank" rel="noopener noreferrer" className="flex min-h-12 items-center justify-between gap-4 px-4 py-3 text-[14px] hover:bg-raised">
                    <span className="min-w-0 truncate">{f.file_name ?? "File"}</span>
                    <span className="shrink-0 text-[12px] text-faint tabular">{fileSize(f.size_bytes)} ↗</span>
                  </a>
                ) : (
                  <p className="flex min-h-12 items-center justify-between gap-4 px-4 py-3 text-[14px]">
                    <span className="min-w-0 truncate">{f.file_name ?? "File"}</span>
                    <span className="shrink-0 text-[12px] text-faint">{SKIPPED[f.skipped_reason ?? ""] ?? "Open in Telegram"}</span>
                  </p>
                )}
              </li>
            ))}
            {otherLinks.map((l) => (
              <li key={l.url}>
                <a href={l.url} target="_blank" rel="noopener noreferrer" className="flex min-h-12 items-center justify-between gap-4 px-4 py-3 text-[14px] hover:bg-raised">
                  <span>{l.label}</span>
                  <span className="min-w-0 truncate text-[12px] text-faint">{new URL(l.url).hostname} ↗</span>
                </a>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {children.length ? (
        <section className="mt-9">
          <SectionTitle>Updates</SectionTitle>
          <ol className="space-y-3 border-l border-line pl-4">
            {children.map((c) => (
              <li key={c.id}>
                <Link href={`/post/${c.id}`} className="block rounded-lg py-1 hover:text-ink">
                  <p className="text-[12px] uppercase tracking-[0.08em] text-muted">
                    {c.round_label ?? c.kind} · {timeAgo(c.posted_at)}
                  </p>
                  <p className="mt-0.5 line-clamp-2 text-[14px]">{c.summary}</p>
                </Link>
              </li>
            ))}
          </ol>
        </section>
      ) : null}

      {message?.text ? (
        <section className="mt-9">
          <SectionTitle
            aside={
              <span className="flex items-center gap-3 text-[12px] text-faint">
                {message.edited_at ? "edited" : null}
                {message.link ? (
                  <a href={message.link} target="_blank" rel="noopener noreferrer" className="text-muted underline decoration-line-strong underline-offset-4 hover:text-ink">
                    Open in Telegram ↗
                  </a>
                ) : null}
              </span>
            }
          >
            Original message
          </SectionTitle>
          <div className={`${card} whitespace-pre-wrap break-words px-4 py-4 text-[14px] leading-relaxed text-ink/90`}>{message.text}</div>
        </section>
      ) : null}
    </article>
  );
}
