import Link from "next/link";
import { btnPrimary } from "@/components/ui";

export default function NotFound() {
  return (
    <main id="main" className="mx-auto flex min-h-[70dvh] max-w-md flex-col justify-center px-5 py-16">
      <p className="text-[13px] font-medium uppercase tracking-[0.08em] text-muted">Not found</p>
      <h1 className="mt-2 text-[26px] font-semibold tracking-[-0.02em]">That page isn&apos;t here</h1>
      <p className="mt-3 text-[15px] text-muted">
        The drive may be from a group you haven&apos;t joined, or it was removed from Telegram.
      </p>
      <Link href="/feed" className={`${btnPrimary} mt-7 self-start`}>
        Go to drives
      </Link>
    </main>
  );
}
