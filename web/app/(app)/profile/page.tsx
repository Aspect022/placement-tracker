import type { Metadata } from "next";
import { deleteAccount } from "@/app/actions";
import { ProfileForm } from "@/components/ProfileForm";
import { btnSecondary, card, Dot, input, SectionTitle } from "@/components/ui";
import { getDepartments, requireStudent } from "@/lib/data";

export const metadata: Metadata = { title: "Profile" };

export default async function ProfilePage({ searchParams }: { searchParams: Promise<{ delete?: string }> }) {
  const profile = await requireStudent();
  const departments = await getDepartments();
  const sp = await searchParams;
  const missing = [
    profile.tenth_pct === null ? "10th %" : null,
    profile.twelfth_pct === null ? "12th / diploma %" : null,
  ].filter(Boolean) as string[];

  return (
    <div className="space-y-10">
      <div>
        <h1 className="text-[26px] font-semibold tracking-[-0.02em]">Profile</h1>
        <p className="mt-2 text-[15px] text-muted">Eligibility updates as soon as you save.</p>
      </div>

      {missing.length ? (
        <p className={`${card} flex gap-3 px-4 py-3 text-[14px] text-ink/90`}>
          <span className="flex h-5 items-center">
            <Dot tone="muted" />
          </span>
          <span>
            Add your {missing.join(" and ")} so every drive can be checked. Until then, drives that ask for it show as
            &ldquo;likely eligible&rdquo;.
          </span>
        </p>
      ) : null}

      <section className={`${card} p-4 sm:p-6`}>
        <ProfileForm profile={profile} departments={departments} submitLabel="Save changes" />
      </section>

      <section>
        <SectionTitle>Account</SectionTitle>
        <div className={`${card} divide-y divide-line`}>
          <form action="/api/auth/logout" method="post" className="flex items-center justify-between gap-4 px-4 py-3">
            <p className="text-[14px] text-muted">
              Signed in with Telegram{profile.telegram_username ? ` as @${profile.telegram_username}` : ""}
            </p>
            <button className={btnSecondary}>Sign out</button>
          </form>
          <details className="px-4 py-3" open={sp.delete === "confirm"}>
            <summary className="flex min-h-11 cursor-pointer list-none items-center text-[14px] text-red">Delete my account</summary>
            <form action={deleteAccount} className="mt-2 space-y-3">
              <p className="text-[14px] text-muted">
                Removes your profile, groups and applied list for good. Type <span className="font-mono text-ink">DELETE</span> to confirm.
              </p>
              <div className="flex gap-2">
                <label htmlFor="confirm" className="sr-only">
                  Type DELETE to confirm
                </label>
                <input id="confirm" name="confirm" autoComplete="off" className={`${input} max-w-48 font-mono`} />
                <button className="press inline-flex min-h-11 items-center rounded-[var(--radius-control)] border border-red/40 px-4 text-[15px] font-medium text-red hover:bg-red-dim">
                  Delete account
                </button>
              </div>
            </form>
          </details>
        </div>
      </section>
    </div>
  );
}
