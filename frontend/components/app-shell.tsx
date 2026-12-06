"use client";

import { Building2, Compass, FlaskConical, LayoutDashboard, LogOut, Mail, Menu, Settings, UserRound, X } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";

import { Avatar } from "@/components/common";
import { Logo } from "@/components/logo";
import { Skeleton } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { useApi } from "@/lib/hooks";
import { cn } from "@/lib/utils";
import type { SystemStatus } from "@/types";

const NAV = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/discover", label: "Discover founders", icon: Compass },
  { href: "/outreach", label: "Outreach", icon: Mail },
  { href: "/startups", label: "Startup database", icon: Building2 },
  { href: "/profile", label: "My profile", icon: UserRound },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function AppShell({ children }: { children: ReactNode }) {
  const { user, loading, logout } = useAuth();
  const router = useRouter();
  const path = usePathname();
  const [open, setOpen] = useState(false);
  const { data: status } = useApi<SystemStatus>(user ? "/api/system/status" : null);

  useEffect(() => {
    if (!loading && !user) router.replace(`/login?next=${encodeURIComponent(path)}`);
  }, [loading, user, router, path]);
  useEffect(() => setOpen(false), [path]);

  if (loading || !user) {
    return (
      <div className="flex min-h-screen">
        <div className="hidden w-60 bg-sidebar md:block" />
        <div className="flex-1 space-y-4 p-8"><Skeleton className="h-8 w-64" /><Skeleton className="h-40 w-full" /></div>
      </div>
    );
  }

  const sidebar = (
    <aside className="flex h-full w-60 flex-col bg-sidebar text-sidebar-foreground">
      <div className="flex h-14 items-center px-5"><Logo dark /></div>
      <nav className="flex-1 space-y-0.5 px-3 py-2">
        {NAV.map(({ href, label, icon: Icon }) => {
          const active = path === href || path.startsWith(href + "/") || (href === "/discover" && path.startsWith("/founders"))
            || (href === "/outreach" && path.startsWith("/emails"));
          return (
            <Link key={href} href={href}
              className={cn("flex items-center gap-2.5 rounded-md px-2.5 py-2 text-[13.5px] transition-colors",
                active ? "bg-white/10 font-medium text-white" : "text-sidebar-muted hover:bg-white/5 hover:text-white")}>
              <Icon className="size-4" />{label}
            </Link>
          );
        })}
      </nav>
      <div className="m-3 rounded-md border border-amber-400/20 bg-amber-400/10 p-3 text-[12px] text-amber-200">
        <div className="flex items-center gap-1.5 font-medium text-amber-100"><FlaskConical className="size-3.5" />Test mode</div>
        <p className="mt-1 leading-snug text-amber-200/80">
          Emails go only to {status?.test_recipient_masked ?? "your test inbox"}. Founders are never contacted.
        </p>
      </div>
      <div className="flex items-center gap-2.5 border-t border-white/10 px-4 py-3">
        <Avatar name={user.full_name} size="sm" />
        <div className="min-w-0 flex-1">
          <div className="truncate text-[13px] font-medium text-white">{user.full_name}</div>
          <div className="truncate text-[11.5px] text-sidebar-muted">{user.email}</div>
        </div>
        <button onClick={logout} title="Log out" className="rounded p-1.5 text-sidebar-muted hover:bg-white/10 hover:text-white"><LogOut className="size-4" /></button>
      </div>
    </aside>
  );

  return (
    <div className="min-h-screen md:pl-60">
      <div className="fixed inset-y-0 left-0 z-30 hidden md:block">{sidebar}</div>
      {open && (
        <div className="fixed inset-0 z-40 md:hidden">
          <div className="absolute inset-0 bg-black/40" onClick={() => setOpen(false)} />
          <div className="relative h-full">{sidebar}</div>
        </div>
      )}
      <header className="sticky top-0 z-20 flex h-14 items-center gap-3 border-b bg-white/80 px-4 backdrop-blur md:px-8">
        <button className="rounded p-1.5 hover:bg-muted md:hidden" onClick={() => setOpen(!open)} aria-label="Menu">
          {open ? <X className="size-5" /> : <Menu className="size-5" />}
        </button>
        <div className="md:hidden"><Logo /></div>
        <div className="ml-auto flex items-center gap-2 text-[12px]">
          <span className="hidden items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50 px-2.5 py-1 font-medium text-amber-800 sm:inline-flex">
            <span className="size-1.5 rounded-full bg-amber-500" />Test mode · sends only to your inbox
          </span>
          {status && (
            <span className={cn("hidden items-center gap-1.5 rounded-full border px-2.5 py-1 lg:inline-flex",
              status.llm_available ? "border-emerald-200 bg-emerald-50 text-emerald-800" : "border-slate-200 bg-slate-50 text-slate-600")}
              title={status.llm_available ? `Provider chain: ${status.llm_chain.join(" → ")}` : "No AI provider — using fact-only templates and TF-IDF"}>
              <span className={cn("size-1.5 rounded-full", status.llm_available ? "bg-emerald-500" : "bg-slate-400")} />
              {status.llm_available ? `AI: ${status.llm_model.split(":").slice(1).join(":")}${status.llm_chain.length > 1 ? ` +${status.llm_chain.length - 1} fallback` : ""}` : "AI: template mode"}
            </span>
          )}
        </div>
      </header>
      <main className="mx-auto max-w-[1200px] animate-fade-in px-4 py-6 md:px-8 md:py-8">{children}</main>
    </div>
  );
}
