const IST = "Asia/Kolkata";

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
  const hours = (t - now) / 3_600_000;
  const sameDay = fmtDay({ dateStyle: "short" }) === new Intl.DateTimeFormat("en-IN", { timeZone: IST, dateStyle: "short" }).format(new Date(now));
  if (sameDay) return { text: `Closes today, ${fmtDay({ hour: "numeric", minute: "2-digit" })}`, tone: "soon" };
  if (hours < 48) return { text: `Closes tomorrow, ${fmtDay({ hour: "numeric", minute: "2-digit" })}`, tone: "soon" };
  const days = Math.ceil(hours / 24);
  if (days <= 7) return { text: `Closes in ${days} days`, tone: "later" };
  return { text: `Closes ${fmtDay({ day: "numeric", month: "short" })}`, tone: "later" };
}

export function fileSize(bytes: number | null): string {
  if (!bytes) return "";
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}
