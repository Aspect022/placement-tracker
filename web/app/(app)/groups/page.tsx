import type { Metadata } from "next";
import { GroupRow } from "@/components/GroupRow";
import { card, Empty, SectionTitle } from "@/components/ui";
import { getGroups, requireStudent } from "@/lib/data";

export const metadata: Metadata = { title: "Groups" };

export default async function GroupsPage() {
  const profile = await requireStudent();
  const groups = await getGroups();
  const joined = groups.filter((g) => g.subscribed);
  const rest = groups.filter((g) => !g.subscribed);

  return (
    <div className="space-y-9">
      <div>
        <h1 className="text-[26px] font-semibold tracking-[-0.02em]">Your groups</h1>
        <p className="mt-2 text-[15px] text-muted">
          Drives from the groups you join show up in your feed. You can join a group only if your Telegram account is in it.
        </p>
      </div>

      <section>
        <SectionTitle>Telegram account</SectionTitle>
        <div className={`${card} flex items-center justify-between gap-4 px-4 py-3`}>
          <div className="min-w-0">
            <p className="truncate text-[15px] font-medium">{profile.telegram_name ?? "Telegram user"}</p>
            <p className="text-[13px] text-muted">{profile.telegram_username ? `@${profile.telegram_username}` : "No public username"}</p>
          </div>
          <span className="text-[13px] text-green">Verified</span>
        </div>
      </section>

      {groups.length === 0 ? (
        <Empty title="No groups are set up yet">
          <p>The person running this site adds the placement groups. Check back soon.</p>
        </Empty>
      ) : (
        <>
          {joined.length ? (
            <section>
              <SectionTitle>In your feed</SectionTitle>
              <ul className={`${card} divide-y divide-line`}>
                {joined.map((g) => (
                  <GroupRow key={g.id} group={g} />
                ))}
              </ul>
            </section>
          ) : null}
          {rest.length ? (
            <section>
              <SectionTitle>Available</SectionTitle>
              <ul className={`${card} divide-y divide-line`}>
                {rest.map((g) => (
                  <GroupRow key={g.id} group={g} />
                ))}
              </ul>
            </section>
          ) : null}
        </>
      )}
    </div>
  );
}
