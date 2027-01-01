const IST = "Asia/Kolkata";
const IST_OFFSET_MS = 5.5 * 3_600_000;

export function timeAgo(iso: string | null | undefined, now = Date.now()): string {
  if (!iso) return "never";
  const s = Math.max(0, Math.round((now - new Date(iso).getTime()) / 1000));
  if (s < 60) return "just now";
  const m = Math.round(s / 60);
  if (m < 60) return `${m} min ago`;
  const h = Math.round(m / 60);
  if (h < 24) return `${h} h ago`;
  const d = Math.round(h / 24);
  return `${d} day${d === 1 ? "" : "s"} ago`;
}

export function shortDate(iso: string): string {
  return new Intl.DateTimeFormat("en-IN", {
    timeZone: IST,
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
  }).format(new Date(iso));
}

/** "Closes in 2 days" / "Closes today, 11:59 pm" / "Closed 3 Dec". */
export function deadlineLabel(iso: string | null, now = Date.now()): { text: string; tone: "soon" | "later" | "past" } | null {
  if (!iso) return null;
  const t = new Date(iso).getTime();
  const fmtDay = (opts: Intl.DateTimeFormatOptions) =>
    new Intl.DateTimeFormat("en-IN", { timeZone: IST, ...opts }).format(new Date(iso));
  if (t < now) return { text: `Closed ${fmtDay({ day: "numeric", month: "short" })}`, tone: "past" };
  // Calendar days in India, not blocks of 24 hours: on the 1st, the 7th is always 6 days away.
  const day = (ms: number) => Math.floor((ms + IST_OFFSET_MS) / 86_400_000);
  const days = day(t) - day(now);
  const time = fmtDay({ hour: "numeric", minute: "2-digit" });
  if (days === 0) return { text: `Closes today, ${time}`, tone: "soon" };
  if (days === 1) return { text: `Closes tomorrow, ${time}`, tone: "soon" };
  if (days <= 7) return { text: `Closes in ${days} days`, tone: "later" };
  return { text: `Closes ${fmtDay({ day: "numeric", month: "short" })}`, tone: "later" };
}

export function fileSize(bytes: number | null): string {
  if (!bytes) return "";
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}
