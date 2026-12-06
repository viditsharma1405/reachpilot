"use client";

import { Inbox, Mail } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";

import { Avatar, EmptyState, ErrorState, PageHeader, STATUS_LABEL, StatusBadge } from "@/components/common";
import { Button, Card, Skeleton } from "@/components/ui";
import { useApi } from "@/lib/hooks";
import { cn, timeAgo } from "@/lib/utils";
import type { Outreach, OutreachStatus } from "@/types";

const TABS: (OutreachStatus | "all")[] = ["all", "draft", "approved", "sent_test", "follow_up", "replied", "rejected"];

export default function OutreachPage() {
  const router = useRouter();
  const { data, error, loading, reload } = useApi<Outreach[]>("/api/outreach");
  const [tab, setTab] = useState<OutreachStatus | "all">("all");
  const counts = useMemo(() => {
    const c: Record<string, number> = { all: data?.length ?? 0 };
    data?.forEach((o) => (c[o.status] = (c[o.status] ?? 0) + 1));
    return c;
  }, [data]);
  const rows = (data ?? []).filter((o) => tab === "all" || o.status === tab);

  return (
    <div>
      <PageHeader title="Outreach" subtitle="Every email you've drafted, approved and sent — and what happened next."
        actions={<Button asChild><Link href="/discover">Find more founders</Link></Button>} />
      <div className="mb-4 flex gap-1 overflow-x-auto border-b">
        {TABS.map((t) => (
          <button key={t} onClick={() => setTab(t)}
            className={cn("-mb-px flex items-center gap-1.5 whitespace-nowrap border-b-2 px-3 py-2 text-[13px] transition-colors",
              tab === t ? "border-primary font-medium text-foreground" : "border-transparent text-muted-foreground hover:text-foreground")}>
            {t === "all" ? "All" : STATUS_LABEL[t]}
            <span className="rounded-full bg-muted px-1.5 text-[11px] tabular-nums">{counts[t] ?? 0}</span>
          </button>
        ))}
      </div>
      {error && <ErrorState message={error} onRetry={reload} />}
      {loading && <Skeleton className="h-64 w-full" />}
      {data && data.length === 0 && (
        <EmptyState icon={<Mail />} title="No outreach yet" description="Pick a founder on the Discover page and generate your first personalised email."
          action={<Button asChild><Link href="/discover">Discover founders</Link></Button>} />
      )}
      {data && data.length > 0 && rows.length === 0 && <EmptyState icon={<Inbox />} title={`Nothing in ${STATUS_LABEL[tab as OutreachStatus]}`} description="Emails will show up here as their status changes." />}
      {rows.length > 0 && (
        <div className="space-y-2 md:hidden">
          {rows.map((o) => (
            <Link key={o.id} href={`/emails/${o.id}`} className="block rounded-lg border bg-white p-3.5 shadow-card active:bg-slate-50">
              <div className="flex items-start gap-2.5">
                <Avatar name={o.founder_name} size="sm" />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate font-medium">{o.founder_name}</span>
                    <StatusBadge status={o.status} />
                  </div>
                  <div className="text-[12px] text-muted-foreground">{o.startup_name}{o.match_score != null ? ` · match ${Math.round(o.match_score)}` : ""}</div>
                  <div className="mt-1 truncate text-[13px] text-slate-700">{o.subject}</div>
                  <div className="mt-1 text-[11.5px] text-muted-foreground">
                    {o.sent_at ? `Sent ${timeAgo(o.sent_at)}` : `Updated ${timeAgo(o.updated_at ?? o.created_at)}`}
                    {o.error_detail && <span className="ml-2 text-red-600">Last send failed</span>}
                  </div>
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}
      {rows.length > 0 && (
        <Card className="hidden overflow-hidden md:block">
          <div className="overflow-x-auto">
            <table className="w-full text-[13px]">
              <thead className="border-b bg-slate-50 text-left text-[12px] text-muted-foreground">
                <tr>
                  <th className="px-4 py-2.5 font-medium">Founder</th>
                  <th className="px-4 py-2.5 font-medium">Subject</th>
                  <th className="px-4 py-2.5 font-medium">Match</th>
                  <th className="px-4 py-2.5 font-medium">Status</th>
                  <th className="px-4 py-2.5 font-medium">Sent</th>
                  <th className="px-4 py-2.5 font-medium">Updated</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {rows.map((o) => (
                  <tr key={o.id} className="group cursor-pointer hover:bg-slate-50/80" onClick={() => router.push(`/emails/${o.id}`)}>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2.5">
                        <Avatar name={o.founder_name} size="sm" />
                        <div><div className="font-medium group-hover:text-primary">{o.founder_name}</div><div className="text-[12px] text-muted-foreground">{o.startup_name}</div></div>
                      </div>
                    </td>
                    <td className="max-w-[320px] truncate px-4 py-3 text-slate-700">{o.subject}</td>
                    <td className="px-4 py-3 tabular-nums">{o.match_score != null ? Math.round(o.match_score) : "—"}</td>
                    <td className="px-4 py-3"><StatusBadge status={o.status} />{o.error_detail && <div className="mt-1 text-[11px] text-red-600">Last send failed</div>}</td>
                    <td className="px-4 py-3 text-muted-foreground">{o.sent_at ? timeAgo(o.sent_at) : "—"}</td>
                    <td className="px-4 py-3 text-muted-foreground">{timeAgo(o.updated_at ?? o.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
