"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const ITEMS = [
  { href: "/feed", label: "Drives" },
  { href: "/groups", label: "Groups" },
  { href: "/profile", label: "Profile" },
];

export function Nav({ mobile = false }: { mobile?: boolean }) {
  const path = usePathname();
  const active = (href: string) => path === href || path.startsWith(`${href}/`) || (href === "/feed" && path.startsWith("/post"));

  if (mobile) {
    return (
      <nav aria-label="Main" className="grid grid-cols-3">
        {ITEMS.map((i) => (
          <Link
            key={i.href}
            href={i.href}
            aria-current={active(i.href) ? "page" : undefined}
            className={`flex min-h-14 items-center justify-center text-[14px] font-medium ${active(i.href) ? "text-ink" : "text-faint"}`}
          >
            {i.label}
          </Link>
        ))}
      </nav>
    );
  }
  return (
    <nav aria-label="Main" className="flex items-center gap-1">
      {ITEMS.map((i) => (
        <Link
          key={i.href}
          href={i.href}
          aria-current={active(i.href) ? "page" : undefined}
          className={`press rounded-lg px-3 py-2 text-[14px] font-medium ${active(i.href) ? "bg-raised text-ink" : "text-muted hover:text-ink"}`}
        >
          {i.label}
        </Link>
      ))}
    </nav>
  );
}
