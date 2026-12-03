import type { ReactNode } from "react";

/** The one button pair. */
export const btnPrimary =
  "press inline-flex min-h-11 items-center justify-center gap-2 rounded-[var(--radius-control)] bg-green px-4 text-[15px] font-medium text-on-green hover:bg-[#52d983] disabled:opacity-50";
export const btnSecondary =
  "press inline-flex min-h-11 items-center justify-center gap-2 rounded-[var(--radius-control)] border border-line bg-surface px-4 text-[15px] font-medium text-ink hover:border-line-strong hover:bg-raised disabled:opacity-50";
export const btnQuiet =
  "press inline-flex min-h-11 items-center justify-center gap-2 rounded-[var(--radius-control)] px-3 text-[15px] text-muted hover:text-ink";

export const card = "rounded-[var(--radius-card)] border border-line bg-surface";

export const input =
  "min-h-11 w-full rounded-[var(--radius-control)] border border-line bg-bg px-3 text-[15px] text-ink placeholder:text-faint focus:border-green focus:outline-none";

export function Dot({ tone }: { tone: "green" | "red" | "muted" }) {
  const c = tone === "green" ? "bg-green" : tone === "red" ? "bg-red" : "bg-faint";
  return <span aria-hidden className={`inline-block size-2 shrink-0 rounded-full ${c}`} />;
}

/** Company initials in a quiet tile: gives every card an anchor without logos or colour. */
export function Monogram({ name, size = "md" }: { name: string; size?: "md" | "lg" }) {
  const words = name
    .replace(/[^\p{L}\p{N}& ]/gu, " ")
    .split(/\s+/)
    .filter((w) => w && !/^(pvt|ltd|limited|inc|the|and|&)$/i.test(w));
  const initials = (words.length > 1 ? words[0][0] + words[1][0] : (words[0] ?? "?").slice(0, 2)).toUpperCase();
  const dims = size === "lg" ? "size-12 text-[16px] rounded-[12px]" : "size-10 text-[14px] rounded-[10px]";
  return (
    <span aria-hidden className={`${dims} flex shrink-0 items-center justify-center border border-line bg-raised font-semibold tracking-tight text-muted`}>
      {initials}
    </span>
  );
}

export function SectionTitle({ children, aside }: { children: ReactNode; aside?: ReactNode }) {
  return (
    <div className="mb-3 flex items-baseline justify-between gap-4">
      <h2 className="text-[13px] font-medium uppercase tracking-[0.08em] text-muted">{children}</h2>
      {aside}
    </div>
  );
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className={`${card} px-5 py-10 text-center`}>
      <p className="font-medium">{title}</p>
      {children ? <div className="mx-auto mt-2 max-w-sm text-[14px] text-muted">{children}</div> : null}
    </div>
  );
}

export function Wordmark() {
  return (
    <span className="inline-flex items-center gap-2 font-semibold tracking-tight">
      <svg width="20" height="20" viewBox="0 0 20 20" aria-hidden>
        <rect x="1" y="1" width="18" height="18" rx="5" fill="var(--color-green)" />
        <path d="M6 10.5l2.6 2.6L14 7.5" stroke="var(--color-on-green)" strokeWidth="2.2" fill="none" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      Placement Tracker
    </span>
  );
}
