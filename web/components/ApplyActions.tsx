"use client";

import { useOptimistic, useTransition } from "react";
import { setApplication } from "@/app/actions";
import { btnPrimary, btnQuiet, btnSecondary, Dot } from "@/components/ui";

type State = "applied" | "not_interested" | null;

interface Props {
  postId: number;
  status: State;
  applyLinks: { label: string; url: string }[];
  telegramLink: string | null;
  isDrive: boolean;
  /** One-line layout for the bar pinned above the phone navigation. */
  compact?: boolean;
}

/** Apply link + "I applied" / "Not interested". Updates instantly, then saves. */
export function ApplyActions({ postId, status, applyLinks, telegramLink, isDrive, compact = false }: Props) {
  const [optimistic, setOptimistic] = useOptimistic<State, State>(status, (_, next) => next);
  const [pending, start] = useTransition();

  const send = (next: "applied" | "not_interested" | "clear") =>
    start(async () => {
      setOptimistic(next === "clear" ? null : next);
      const form = new FormData();
      form.set("post_id", String(postId));
      form.set("status", next);
      await setApplication(form);
    });

  const primaryApply = applyLinks[0];

  if (compact) {
    return (
      <div className="flex items-center gap-2" aria-busy={pending}>
        {primaryApply ? (
          <a href={primaryApply.url} target="_blank" rel="noopener noreferrer" className={`${btnPrimary} min-w-0 flex-1 px-3`}>
            <span className="truncate">{primaryApply.label.replace(/\s*\(.*\)\s*$/, "")}</span> <span aria-hidden>↗</span>
          </a>
        ) : null}
        {isDrive ? (
          optimistic === "applied" ? (
            <button
              type="button"
              onClick={() => send("clear")}
              aria-label="Applied. Tap to undo"
              className={`${btnSecondary} shrink-0 border-green/40 text-green ${primaryApply ? "" : "flex-1"}`}
            >
              <Dot tone="green" /> Applied
            </button>
          ) : (
            <>
              <button type="button" onClick={() => send("applied")} className={`${primaryApply ? btnSecondary : btnPrimary} shrink-0 ${primaryApply ? "" : "flex-1"}`}>
                I applied
              </button>
              {optimistic !== "not_interested" ? (
                <button type="button" onClick={() => send("not_interested")} className={`${btnQuiet} shrink-0 px-2`}>
                  Hide
                </button>
              ) : (
                <button type="button" onClick={() => send("clear")} className={`${btnQuiet} shrink-0 px-2`}>
                  Unhide
                </button>
              )}
            </>
          )
        ) : null}
      </div>
    );
  }

  return (
    <div className="flex flex-wrap items-center gap-2" aria-busy={pending}>
      {applyLinks.map((l, i) => (
        <a key={l.url} href={l.url} target="_blank" rel="noopener noreferrer" className={i === 0 ? btnPrimary : btnSecondary}>
          {l.label} <span aria-hidden>↗</span>
        </a>
      ))}
      {isDrive ? (
        optimistic === "applied" ? (
          <>
            <span className="inline-flex min-h-11 items-center gap-2 px-1 text-[15px] font-medium text-green" role="status">
              <Dot tone="green" /> Applied
            </span>
            <button type="button" onClick={() => send("clear")} className={btnQuiet}>
              Undo
            </button>
          </>
        ) : (
          <>
            <button type="button" onClick={() => send("applied")} className={primaryApply ? btnSecondary : btnPrimary}>
              I applied
            </button>
            {optimistic === "not_interested" ? (
              <button type="button" onClick={() => send("clear")} className={btnQuiet}>
                Hidden from your feed · Undo
              </button>
            ) : (
              <button type="button" onClick={() => send("not_interested")} className={btnQuiet}>
                Not interested
              </button>
            )}
          </>
        )
      ) : null}
      {telegramLink ? (
        <a href={telegramLink} target="_blank" rel="noopener noreferrer" className={btnQuiet}>
          Open in Telegram <span aria-hidden>↗</span>
        </a>
      ) : null}
    </div>
  );
}
