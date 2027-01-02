"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { LogoutButton } from "@/app/logout-button";
import type { ReactNode } from "react";

type Item = { href: string; label: string; icon: ReactNode; exact?: boolean };

function Icon({ d }: { d: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      className="h-[18px] w-[18px]"
      aria-hidden="true"
    >
      <path d={d} />
    </svg>
  );
}

const ITEMS: Item[] = [
  {
    href: "/",
    label: "Dashboard",
    exact: true,
    icon: <Icon d="M4 13h6V4H4v9Zm0 7h6v-4H4v4Zm10 0h6v-9h-6v9Zm0-16v4h6V4h-6Z" />,
  },
  {
    href: "/stories",
    label: "Stories",
    icon: <Icon d="M5 4h11l3 3v13H5V4Zm3 5h8M8 13h8M8 17h5" />,
  },
  {
    href: "/analytics",
    label: "Analytics",
    icon: <Icon d="M4 20V10m5 10V4m5 16v-7m5 7V8" />,
  },
  {
    href: "/monitor",
    label: "Monitor",
    icon: <Icon d="M3 12h4l2.5-6 4 12 2.5-6h5" />,
  },
];

function Brand() {
  return (
    <Link href="/" className="group flex items-center gap-2.5">
      <span className="relative flex h-8 w-8 items-center justify-center rounded-lg bg-accent/15 ring-1 ring-accent/40">
        <span className="h-2 w-2 rounded-full bg-accent shadow-[0_0_12px_2px_rgba(225,29,72,0.7)]" />
      </span>
      <span className="leading-none">
        <span className="block text-[13px] font-bold uppercase tracking-[0.18em] text-neutral-100">
          Hindu Watch
        </span>
        <span className="mt-1 block text-[10px] uppercase tracking-[0.22em] text-neutral-500">
          Newsroom
        </span>
      </span>
    </Link>
  );
}

function active(pathname: string, item: Item): boolean {
  return item.exact ? pathname === item.href : pathname.startsWith(item.href);
}

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  if (pathname === "/login") return <>{children}</>;

  return (
    <div className="min-h-screen lg:flex">
      {/* Desktop rail */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-[232px] flex-col border-r border-line/80 bg-ink/80 px-4 py-6 backdrop-blur lg:flex">
        <Brand />

        <nav className="mt-9 space-y-1">
          {ITEMS.map((item) => {
            const on = active(pathname, item);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`group flex items-center gap-3 rounded-lg px-3 py-2.5 text-[13px] font-medium transition-colors ${
                  on
                    ? "bg-panel2 text-neutral-50 shadow-panel"
                    : "text-neutral-500 hover:bg-panel/60 hover:text-neutral-200"
                }`}
              >
                <span className={on ? "text-accent" : "text-neutral-600 group-hover:text-neutral-400"}>
                  {item.icon}
                </span>
                {item.label}
                {on ? <span className="ml-auto h-1.5 w-1.5 rounded-full bg-accent" /> : null}
              </Link>
            );
          })}
        </nav>

        <div className="mt-auto space-y-4">
          <div className="rounded-lg border border-line/70 bg-panel/50 p-3">
            <p className="text-[10px] uppercase tracking-[0.18em] text-neutral-600">Autonomous</p>
            <p className="mt-1 text-[11px] leading-relaxed text-neutral-500">
              Ticks every 30 min, 09:00–23:00 IST. Cards post straight to Telegram.
            </p>
          </div>
          <div className="flex items-center justify-between px-1">
            <span className="text-[11px] text-neutral-600">signed in</span>
            <LogoutButton />
          </div>
        </div>
      </aside>

      {/* Mobile top bar */}
      <header className="sticky top-0 z-30 flex items-center justify-between border-b border-line/80 bg-ink/90 px-4 py-3 backdrop-blur lg:hidden">
        <Brand />
        <LogoutButton />
      </header>

      <div className="min-w-0 flex-1 lg:pl-[232px]">
        <div className="mx-auto max-w-[1180px] px-4 pb-28 pt-5 sm:px-6 lg:pb-20 lg:pt-8">
          {children}
        </div>
      </div>

      {/* Mobile bottom nav */}
      <nav className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-4 border-t border-line/80 bg-ink/95 pb-[env(safe-area-inset-bottom)] backdrop-blur lg:hidden">
        {ITEMS.map((item) => {
          const on = active(pathname, item);
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex flex-col items-center gap-1 py-2.5 text-[10px] font-medium ${
                on ? "text-accent" : "text-neutral-500"
              }`}
            >
              {item.icon}
              {item.label}
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
