"use client";

import Link from "next/link";
import { btnPrimary, btnSecondary } from "@/components/ui";

export default function ErrorPage({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <main id="main" className="mx-auto flex min-h-[70dvh] max-w-md flex-col justify-center px-5 py-16">
      <p className="text-[13px] font-medium uppercase tracking-[0.08em] text-muted">Something broke</p>
      <h1 className="mt-2 text-[26px] font-semibold tracking-[-0.02em]">This page didn&apos;t load</h1>
      <p className="mt-3 text-[15px] text-muted">Usually a retry fixes it. If it keeps happening, the database or the network may be down for a moment.</p>
      <div className="mt-7 flex gap-2">
        <button onClick={reset} className={btnPrimary}>
          Try again
        </button>
        <Link href="/feed" className={btnSecondary}>
          Go to drives
        </Link>
      </div>
    </main>
  );
}
