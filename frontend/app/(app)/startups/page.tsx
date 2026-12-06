"use client";

import { ExternalLink, Search } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";

import { ErrorState, PageHeader, VerificationBadge } from "@/components/common";
import { Badge, Card, Input, Select, Skeleton } from "@/components/ui";
import { useApi } from "@/lib/hooks";
import type { Startup } from "@/types";

export default function StartupsPage() {
  const { data, error, loading, reload } = useApi<Startup[]>("/api/startups");
  const [q, setQ] = useState("");
  const [industry, setIndustry] = useState("");
  const industries = useMemo(() => Array.from(new Set((data ?? []).map((s) => s.industry))).sort(), [data]);
  const rows = (data ?? []).filter((s) => (!industry || s.industry === industry) && (!q || `${s.name} ${s.description} ${s.tags.join(" ")}`.toLowerCase().includes(q.toLowerCase())));
  const founders = (data ?? []).reduce((n, s) => n + s.founders.length, 0);
  const mxValid = (data ?? []).filter((s) => s.mx_status === "valid").length;

  return (
    <div>
      <PageHeader title="Startup database"
        subtitle={data ? `${data.length} Indian startups · ${founders} founders · hand-researched from public sources, verified ${data[0]?.last_verified ?? ""}` : "Our curated pool of Indian startups."} />
      {data && (
        <div className="mb-5 grid gap-3 sm:grid-cols-3">
          <Card className="p-4 text-[13px]"><div className="text-muted-foreground">Sourcing</div><div className="mt-1">Company sites, YC directory, reputable press (YourStory, Inc42, TechCrunch, Entrepreneur India) — every record cites its URLs.</div></Card>
          <Card className="p-4 text-[13px]"><div className="text-muted-foreground">Founder emails</div><div className="mt-1">0 guessed emails stored. Domains with live MX records: <span className="font-semibold">{mxValid}/{data.length}</span>.</div></Card>
          <Card className="p-4 text-[13px]"><div className="text-muted-foreground">Verification</div><div className="mt-1">Founder details marked <Badge tone="amber">Partially verified</Badge> when sources disagree or only one source exists.</div></Card>
        </div>
      )}
      <Card className="mb-4 flex flex-wrap gap-2 p-3">
        <div className="relative min-w-[220px] flex-1"><Search className="absolute left-2.5 top-2.5 size-4 text-muted-foreground" /><Input className="pl-8" placeholder="Search startups" value={q} onChange={(e) => setQ(e.target.value)} /></div>
        <Select value={industry} onChange={(e) => setIndustry(e.target.value)}><option value="">All industries</option>{industries.map((i) => <option key={i}>{i}</option>)}</Select>
      </Card>
      {error && <ErrorState message={error} onRetry={reload} />}
      {loading && <Skeleton className="h-96 w-full" />}
      <div className="grid gap-4 md:grid-cols-2">
        {rows.map((s) => (
          <Card key={s.id} className="flex flex-col p-5">
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="flex items-center gap-2"><h3 className="font-semibold">{s.name}</h3><VerificationBadge status={s.verification_status} /></div>
                <div className="mt-0.5 text-[12.5px] text-muted-foreground">{s.industry} · {s.headquarters}{s.founded_year ? ` · ${s.founded_year}` : ""}{s.funding_stage ? ` · ${s.funding_stage}` : ""}</div>
              </div>
              <a href={s.website} target="_blank" rel="noreferrer" className="text-muted-foreground hover:text-primary" title={s.website}><ExternalLink className="size-4" /></a>
            </div>
            <p className="mt-3 line-clamp-3 text-[13px] leading-relaxed text-slate-700">{s.description}</p>
            <div className="mt-3 flex flex-wrap gap-1">{s.tags.slice(0, 4).map((t) => <Badge key={t} tone="indigo">{t}</Badge>)}</div>
            <div className="mt-4 flex-1 border-t pt-3">
              <div className="mb-1.5 text-[11.5px] font-medium uppercase tracking-wide text-muted-foreground">Founders</div>
              <div className="flex flex-wrap gap-x-3 gap-y-1">
                {s.founders.map((f) => <Link key={f.id} href={`/founders/${f.id}`} className="text-[13px] text-primary hover:underline">{f.full_name}</Link>)}
              </div>
            </div>
            <div className="mt-3 flex items-center justify-between text-[11.5px] text-muted-foreground">
              <span>{s.source_urls.length} sources</span>
              <span>MX: {s.mx_status === "valid" ? <span className="text-emerald-700">valid</span> : s.mx_status ?? "unchecked"}</span>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
