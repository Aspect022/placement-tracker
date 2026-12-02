"use client";

import { useActionState } from "react";
import { saveProfile, type FormState } from "@/app/actions";
import { btnPrimary, input } from "@/components/ui";

interface Props {
  profile: {
    full_name: string | null;
    usn: string | null;
    department: string | null;
    batch: number | null;
    cgpa: number | null;
    tenth_pct: number | null;
    twelfth_pct: number | null;
    diploma: boolean;
    active_backlogs: number;
    backlog_history: boolean;
  };
  departments: { code: string; name: string }[];
  submitLabel: string;
}

function Field({
  label,
  name,
  hint,
  error,
  children,
}: {
  label: string;
  name: string;
  hint?: string;
  error?: string;
  children: React.ReactNode;
}) {
  return (
    <div>
      <label htmlFor={name} className="mb-1.5 block text-[14px] font-medium">
        {label}
      </label>
      {children}
      {error ? (
        <p id={`${name}-error`} className="mt-1.5 text-[13px] text-red">
          {error}
        </p>
      ) : hint ? (
        <p className="mt-1.5 text-[13px] text-muted">{hint}</p>
      ) : null}
    </div>
  );
}

export function ProfileForm({ profile, departments, submitLabel }: Props) {
  const [state, action, pending] = useActionState<FormState, FormData>(saveProfile, {});
  const e = state.fieldErrors ?? {};
  const sent = state.values;
  const v = (x: number | null) => (x === null || x === undefined ? "" : String(x));
  const val = (name: string, fallback: string) => (sent ? (sent[name] ?? "") : fallback);
  const on = (name: string, fallback: boolean) => (sent ? sent[name] === "on" : fallback);
  const year = new Date().getFullYear();

  return (
    <form key={JSON.stringify(sent ?? {})} action={action} className="space-y-5" noValidate>
      <Field label="Full name" name="full_name" error={e.full_name}>
        <input id="full_name" name="full_name" defaultValue={val("full_name", profile.full_name ?? "")} autoComplete="name" className={input} aria-invalid={!!e.full_name} />
      </Field>

      <Field label="USN" name="usn" hint="Used to find you in shortlists later." error={e.usn}>
        <input id="usn" name="usn" defaultValue={val("usn", profile.usn ?? "")} autoCapitalize="characters" spellCheck={false} placeholder="1AB21CS001" className={`${input} font-mono uppercase`} aria-invalid={!!e.usn} />
      </Field>

      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
        <Field label="Branch" name="department" error={e.department}>
          <select id="department" name="department" defaultValue={val("department", profile.department ?? "")} className={input} aria-invalid={!!e.department}>
            <option value="" disabled>
              Choose…
            </option>
            {departments.map((d) => (
              <option key={d.code} value={d.code}>
                {d.name} ({d.code})
              </option>
            ))}
          </select>
        </Field>
        <Field label="Graduation year" name="batch" error={e.batch}>
          <input id="batch" name="batch" type="number" inputMode="numeric" min={2015} max={2040} defaultValue={val("batch", v(profile.batch))} placeholder={String(year + 1)} className={`${input} tabular`} aria-invalid={!!e.batch} />
        </Field>
      </div>

      <div className="grid grid-cols-3 gap-3">
        <Field label="CGPA" name="cgpa" error={e.cgpa}>
          <input id="cgpa" name="cgpa" type="number" inputMode="decimal" step="0.01" min={0} max={10} defaultValue={val("cgpa", v(profile.cgpa))} placeholder="8.25" className={`${input} tabular`} aria-invalid={!!e.cgpa} />
        </Field>
        <Field label="10th %" name="tenth_pct" error={e.tenth_pct}>
          <input id="tenth_pct" name="tenth_pct" type="number" inputMode="decimal" step="0.01" min={0} max={100} defaultValue={val("tenth_pct", v(profile.tenth_pct))} className={`${input} tabular`} aria-invalid={!!e.tenth_pct} />
        </Field>
        <Field label="12th / Dip. %" name="twelfth_pct" error={e.twelfth_pct}>
          <input id="twelfth_pct" name="twelfth_pct" type="number" inputMode="decimal" step="0.01" min={0} max={100} defaultValue={val("twelfth_pct", v(profile.twelfth_pct))} className={`${input} tabular`} aria-invalid={!!e.twelfth_pct} />
        </Field>
      </div>

      <Field label="Active backlogs" name="active_backlogs" error={e.active_backlogs}>
        <input id="active_backlogs" name="active_backlogs" type="number" inputMode="numeric" min={0} max={50} defaultValue={val("active_backlogs", String(profile.active_backlogs ?? 0))} className={`${input} tabular sm:max-w-40`} aria-invalid={!!e.active_backlogs} />
      </Field>

      <fieldset className="space-y-3">
        <legend className="sr-only">Other details</legend>
        <label className="flex min-h-11 items-center gap-3 text-[15px]">
          <input type="checkbox" name="backlog_history" defaultChecked={on("backlog_history", profile.backlog_history)} className="size-5 accent-[var(--color-green)]" />
          I&apos;ve had a backlog before (even if cleared)
        </label>
        <label className="flex min-h-11 items-center gap-3 text-[15px]">
          <input type="checkbox" name="diploma" defaultChecked={on("diploma", profile.diploma)} className="size-5 accent-[var(--color-green)]" />
          I joined through diploma / lateral entry
        </label>
      </fieldset>

      {state.error ? <p className="text-[14px] text-red">{state.error}</p> : null}
      {state.ok ? <p className="text-[14px] text-green">Saved.</p> : null}

      <button type="submit" disabled={pending} className={`${btnPrimary} w-full sm:w-auto`}>
        {pending ? "Saving…" : submitLabel}
      </button>
    </form>
  );
}
