"use client";

import { useActionState } from "react";
import { joinGroup, leaveGroup, type FormState } from "@/app/actions";
import { btnPrimary, btnSecondary, input, Monogram } from "@/components/ui";
import type { GroupRow as Group } from "@/lib/data";

function describe(g: Group): string {
  if (g.subscribed) return g.chat_kind === "channel" ? "Channel" : "Group";
  if (g.is_member) return "You're a member";
  if (g.needs_code) return "Enter the join code posted in this channel";
  if (!g.require_membership) return "Open to all students";
  if (g.members_visible === false) return "Members can't be verified yet";
  return "Your Telegram account isn't in this group";
}

export function GroupRow({ group: g }: { group: Group }) {
  const [state, join, pending] = useActionState<FormState, FormData>(joinGroup, {});
  const canJoinNow = g.can_join && !g.needs_code;

  return (
    <li className="px-4 py-3">
      <div className="flex items-center justify-between gap-4">
        <div className="flex min-w-0 items-center gap-3">
          <Monogram name={g.title} />
          <div className="min-w-0">
            <p className="truncate text-[15px] font-medium">{g.title}</p>
            <p className="text-[13px] text-muted">{describe(g)}</p>
          </div>
        </div>
        {g.subscribed ? (
          <form action={leaveGroup}>
            <input type="hidden" name="group_id" value={g.id} />
            <button className={btnSecondary}>Leave</button>
          </form>
        ) : canJoinNow || g.is_member ? (
          <form action={join}>
            <input type="hidden" name="group_id" value={g.id} />
            <button disabled={pending} className={btnPrimary}>
              {pending ? "Joining…" : "Join"}
            </button>
          </form>
        ) : null}
      </div>
      {!g.subscribed && !g.is_member && g.needs_code ? (
        <form action={join} className="mt-3 flex gap-2">
          <input type="hidden" name="group_id" value={g.id} />
          <label htmlFor={`code-${g.id}`} className="sr-only">
            Join code for {g.title}
          </label>
          <input id={`code-${g.id}`} name="code" autoComplete="off" autoCapitalize="characters" spellCheck={false} placeholder="Join code" className={`${input} font-mono uppercase`} />
          <button disabled={pending} className={btnPrimary}>
            Join
          </button>
        </form>
      ) : null}
      {state.error ? <p className="mt-2 text-[13px] text-red">{state.error}</p> : null}
    </li>
  );
}
