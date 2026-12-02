import Link from "next/link";
import { Nav } from "@/components/Nav";
import { Wordmark } from "@/components/ui";
import { getLastSync, requireStudent } from "@/lib/data";
import { timeAgo } from "@/lib/format";

export default async function AppLayout({ children }: { children: React.ReactNode }) {
  await requireStudent();
  const sync = await getLastSync();

  return (
    <div className="min-h-dvh pb-24 sm:pb-10">
      <header className="sticky top-0 z-20 border-b border-line bg-bg/95 backdrop-blur supports-[backdrop-filter]:bg-bg/80">
        <div className="mx-auto flex h-14 max-w-3xl items-center justify-between gap-4 px-5 sm:px-6">
          <Link href="/feed" className="press rounded-md">
            <Wordmark />
          </Link>
          <div className="hidden sm:block">
            <Nav />
          </div>
          <p className="text-[12px] text-faint tabular" title={sync ? new Date(sync.finished_at).toLocaleString("en-IN") : undefined}>
            {sync?.status === "failed" ? <span className="text-red">Last sync failed</span> : <>Synced {timeAgo(sync?.finished_at)}</>}
          </p>
        </div>
      </header>
      <main id="main" className="mx-auto max-w-3xl px-5 pt-6 sm:px-6">
        {children}
      </main>
      <div className="fixed inset-x-0 bottom-0 z-20 border-t border-line bg-bg/95 pb-[env(safe-area-inset-bottom)] backdrop-blur sm:hidden">
        <Nav mobile />
      </div>
    </div>
  );
}
