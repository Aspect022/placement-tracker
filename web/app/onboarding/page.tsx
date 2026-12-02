import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { ProfileForm } from "@/components/ProfileForm";
import { Wordmark } from "@/components/ui";
import { getDepartments, getProfile } from "@/lib/data";

export const metadata: Metadata = { title: "Your details" };

export default async function Onboarding() {
  const profile = await getProfile();
  if (!profile) redirect("/");
  if (profile.onboarded_at) redirect("/feed");
  const departments = await getDepartments();
  const first = profile.telegram_name?.split(" ")[0];

  return (
    <main id="main" className="mx-auto max-w-xl px-5 py-8 sm:px-6">
      <Wordmark />
      <h1 className="mt-12 text-[28px] font-semibold tracking-[-0.02em]">
        {first ? `Hi ${first}, a few details first` : "A few details first"}
      </h1>
      <p className="mt-2 text-[15px] text-muted">
        These decide which drives you&apos;re eligible for. Only you can see them, and you can change them any time.
      </p>
      <div className="mt-8">
        <ProfileForm
          profile={{ ...profile, full_name: profile.full_name ?? profile.telegram_name }}
          departments={departments} submitLabel="Save and choose groups" />
      </div>
    </main>
  );
}
