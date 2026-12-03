import { card } from "@/components/ui";

/** Shown while a page's data loads: the same shapes as the cards, no spinner. */
export default function Loading() {
  return (
    <div aria-busy="true" aria-label="Loading" className="animate-pulse motion-reduce:animate-none">
      <div className="mb-6 h-4 w-20 rounded bg-raised" />
      <div className="mb-7 h-8 w-64 rounded bg-raised" />
      <div className="mb-5 h-10 w-full rounded bg-surface" />
      <ul className="space-y-3">
        {[0, 1, 2].map((i) => (
          <li key={i} className={`${card} flex gap-3.5 p-4 sm:p-5`}>
            <div className="size-10 shrink-0 rounded-[10px] bg-raised" />
            <div className="flex-1 space-y-2.5">
              <div className="h-4 w-1/2 rounded bg-raised" />
              <div className="h-3.5 w-3/4 rounded bg-raised" />
              <div className="h-3.5 w-2/5 rounded bg-raised" />
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
