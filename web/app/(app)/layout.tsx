import Link from "next/link";
import { Nav } from "@/components/Nav";
import { Wordmark } from "@/components/ui";
import { getLastSync, requireStudent } from "@/lib/data";
import { timeAgo } from "@/lib/format";

export default async function AppLayout({ children }: { children: React.ReactNode }) {
  const profile = await requireStudent();
  const sync = await getLastSync();
  const failed = sync?.status === "failed";
  const initial = (profile.full_name ?? profile.telegram_name ?? "?").trim()[0]?.toUpperCase() ?? "?";

  return (
    <div className="min-h-dvh pb-24 sm:pb-12">
      <header className="sticky top-0 z-30 border-b border-line bg-bg/90 backdrop-blur-md">
        <div className="mx-auto flex h-14 max-w-3xl items-center justify-between gap-4 px-5 sm:px-6">
          <Link href="/feed" className="press rounded-md" aria-label="Placement Tracker, drives">
            <Wordmark />
          </Link>
          <div className="hidden sm:block">
            <Nav />
          </div>
          <div className="flex items-center gap-3">
            <p
              className="flex items-center gap-1.5 text-[12px] text-faint tabular"
              title={sync ? `Last sync finished ${new Date(sync.finished_at).toLocaleString("en-IN")}` : "No sync has finished yet"}
            >
              <span aria-hidden className={`size-1.5 rounded-full ${failed ? "bg-red" : sync ? "bg-green" : "bg-faint"}`} />
              {failed ? <span className="text-red">Sync failed</span> : sync ? <>Synced {timeAgo(sync.finished_at)}</> : <>Not synced yet</>}
            </p>
            <Link
              href="/profile"
              aria-label="Your profile"
              className="press hidden size-8 items-center justify-center rounded-full border border-line bg-raised text-[13px] font-semibold text-muted hover:text-ink sm:flex"
            >
              {initial}
            </Link>
          </div>
        </div>
      </header>
      <main id="main" className="mx-auto max-w-3xl px-5 pt-7 sm:px-6">
        {children}
      </main>
      <div className="fixed inset-x-0 bottom-0 z-30 border-t border-line bg-bg/90 pb-[env(safe-area-inset-bottom)] backdrop-blur-md sm:hidden">
        <Nav mobile />
      </div>
    </div>
  );
}
