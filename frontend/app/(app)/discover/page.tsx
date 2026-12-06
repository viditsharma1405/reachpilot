"use client";

import { ChevronDown, Compass, GraduationCap, MapPin, RefreshCw, Search, SlidersHorizontal, Sparkles } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useMemo, useState } from "react";
import { toast } from "sonner";

import { Avatar, EmptyState, ErrorState, PageHeader, ScoreBar, ScoreRing, StatusBadge, VerificationBadge } from "@/components/common";
import { GenerateEmailButton } from "@/components/generate-email-button";
import { Alert, Badge, Button, Card, Input, Select, Skeleton } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { useApi } from "@/lib/hooks";
import { cn, scoreTone } from "@/lib/utils";
import type { Match, Profile, Recommendations } from "@/types";

type Facets = { industries: string[]; locations: string[]; stages: string[] };

function MatchCard({ m, weights }: { m: Match; weights: Record<string, number> }) {
  const [open, setOpen] = useState(false);
  const f = m.founder;
  const s = f.startup;
  const tone = scoreTone(m.score);
  return (
    <Card className="transition-shadow hover:shadow-pop">
      <div className="flex flex-col gap-4 p-5 sm:flex-row">
        <div className="flex min-w-0 flex-1 gap-4">
          <Avatar name={f.full_name} />
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
              <Link href={`/founders/${f.id}`} className="text-[15px] font-semibold hover:text-primary">{f.full_name}</Link>
              <span className="text-[13px] text-muted-foreground">{f.designation} · <span className="font-medium text-foreground">{s.name}</span></span>
              {m.outreach_status && <StatusBadge status={m.outreach_status} />}
            </div>
            <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
              <Badge tone="indigo">{s.industry}</Badge>
              <Badge><MapPin className="size-3" />{s.headquarters.split(",")[0].split("/")[0].trim()}</Badge>
              {s.funding_stage && <Badge>{s.funding_stage}</Badge>}
              {f.verification_status !== "verified" && <VerificationBadge status={f.verification_status} />}
            </div>
            {m.commonalities.length > 0 && (
              <div className="mt-3 inline-flex items-center gap-1.5 rounded-md bg-emerald-50 px-2 py-1 text-[12.5px] font-medium text-emerald-800">
                <GraduationCap className="size-3.5" />{m.commonalities[0]}
              </div>
            )}
            <ul className="mt-2.5 space-y-1">
              {m.reasons.filter((r) => !m.commonalities.includes(r)).slice(0, 3).map((r) => (
                <li key={r} className="flex gap-2 text-[13px] leading-snug text-slate-700">
                  <span className="mt-[7px] size-1 shrink-0 rounded-full bg-indigo-400" />{r}
                </li>
              ))}
            </ul>
            {m.matched_skills.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-1">
                {m.matched_skills.slice(0, 6).map((sk) => <span key={sk} className="rounded bg-slate-100 px-1.5 py-0.5 text-[11.5px] text-slate-700">{sk}</span>)}
              </div>
            )}
          </div>
        </div>
        <div className="flex shrink-0 flex-row items-center justify-between gap-3 border-t pt-4 sm:w-44 sm:flex-col sm:items-end sm:border-l sm:border-t-0 sm:pl-5 sm:pt-0">
          <div className="flex items-center gap-2.5 sm:flex-col sm:items-end">
            <ScoreRing score={m.score} size={56} />
            <span className={cn("text-[11.5px] font-medium", tone.text)}>{tone.label}</span>
          </div>
          <div className="flex flex-col items-end gap-1.5">
            <GenerateEmailButton founderId={f.id} outreachId={m.outreach_id} outreachStatus={m.outreach_status} />
            <Button size="sm" variant="ghost" asChild><Link href={`/founders/${f.id}`}>View profile</Link></Button>
          </div>
        </div>
      </div>
      <button onClick={() => setOpen(!open)} className="flex w-full items-center gap-1 border-t px-5 py-2 text-[12px] text-muted-foreground hover:bg-slate-50">
        <ChevronDown className={cn("size-3.5 transition-transform", open && "rotate-180")} />How this score was calculated
      </button>
      {open && (
        <div className="grid gap-4 border-t bg-slate-50/50 px-5 py-4 sm:grid-cols-5">
          <ScoreBar label="Skills" value={m.components.skill} weight={weights.skill} />
          <ScoreBar label="Industry" value={m.components.industry} weight={weights.industry} />
          <ScoreBar label="Target role" value={m.components.role} weight={weights.role} />
          <ScoreBar label="Experience" value={m.components.experience} weight={weights.experience} />
          <div className="text-[12px]">
            <div className="mb-1 text-muted-foreground">Shared-background bonus</div>
            <div className="font-medium">+{m.components.commonality_bonus}</div>
            {m.components.contact_fit != null && (
              <div className="mt-1 text-muted-foreground" title="How suitable this co-founder is as your first contact (part of the role score)">
                Contact fit {Math.round((m.components.contact_fit ?? 0) * 100)}%
              </div>
            )}
          </div>
          <p className="text-[11.5px] text-muted-foreground sm:col-span-5">
            Score = {weights.skill}·Skills + {weights.industry}·Industry + {weights.role}·Role + {weights.experience}·Experience + shared-background bonus (max +10). Semantic similarity via {m.semantic_method.startsWith("embeddings") ? "local embeddings (nomic-embed-text)" : "TF-IDF"}.
          </p>
        </div>
      )}
    </Card>
  );
}

function Discover() {
  const params = useSearchParams();
  const [filters, setFilters] = useState({ industry: "", location: "", stage: "", role: "", min_score: "0" });
  const [q, setQ] = useState("");
  const [recomputing, setRecomputing] = useState(false);
  const query = useMemo(() => {
    const p = new URLSearchParams();
    Object.entries(filters).forEach(([k, v]) => v && v !== "0" && p.set(k, v));
    p.set("limit", "200");
    return `/api/matching/recommendations?${p}`;
  }, [filters]);
  const { data, error, loading, reload } = useApi<Recommendations>(query);
  const { data: facets } = useApi<Facets>("/api/startups/facets");
  const { data: profile } = useApi<Profile>("/api/profile");

  const results = useMemo(() => {
    const needle = q.trim().toLowerCase();
    if (!data || !needle) return data?.results ?? [];
    return data.results.filter((m) => `${m.founder.full_name} ${m.founder.startup.name} ${m.founder.startup.description}`.toLowerCase().includes(needle));
  }, [data, q]);

  async function recompute() {
    setRecomputing(true);
    try {
      await api("/api/matching/recommendations", { method: "POST" });
      await reload();
      toast.success("Recommendations refreshed");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Matching failed");
    } finally {
      setRecomputing(false);
    }
  }

  const hasFilters = Object.values(filters).some((v) => v && v !== "0") || q;
  const profileEmpty = profile && !profile.skills.length && !profile.target_roles.length && !profile.preferred_industries.length;

  return (
    <div>
      <PageHeader title="Discover founders"
        subtitle={data && data.total > 0 ? <>{data.total} founders ranked for you · {data.semantic_method.startsWith("embeddings") ? "semantic embeddings" : "TF-IDF similarity"} + structured matching</> : "Founders from our curated Indian startup database, ranked by relevance to you."}
        actions={<Button variant="secondary" onClick={recompute} loading={recomputing}><RefreshCw />Re-run matching</Button>} />

      {data?.stale && (
        <Alert tone="amber" className="mb-5" title="Your profile changed since these matches were calculated">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span>Scores and reasons below reflect your previous profile.</span>
            <Button size="sm" onClick={recompute} loading={recomputing}><RefreshCw />Update matches</Button>
          </div>
        </Alert>
      )}
      {params.get("fresh") && data && data.total > 0 && !data.stale && (
        <Alert tone="green" className="mb-5" title="Your matches are ready">Start with the top few — open a profile to see why they match, then generate an email.</Alert>
      )}

      <Card className="mb-5 p-3">
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative min-w-[200px] flex-1">
            <Search className="absolute left-2.5 top-2.5 size-4 text-muted-foreground" />
            <Input className="pl-8" placeholder="Search founder or startup" value={q} onChange={(e) => setQ(e.target.value)} />
          </div>
          <SlidersHorizontal className="ml-1 size-4 text-muted-foreground" />
          <Select value={filters.industry} onChange={(e) => setFilters({ ...filters, industry: e.target.value })} aria-label="Industry">
            <option value="">All industries</option>{facets?.industries.map((i) => <option key={i}>{i}</option>)}
          </Select>
          <Select value={filters.location} onChange={(e) => setFilters({ ...filters, location: e.target.value })} aria-label="Location">
            <option value="">All locations</option>{facets?.locations.map((i) => <option key={i}>{i}</option>)}
          </Select>
          <Select value={filters.stage} onChange={(e) => setFilters({ ...filters, stage: e.target.value })} aria-label="Stage">
            <option value="">Any stage</option>{facets?.stages.map((i) => <option key={i}>{i}</option>)}
          </Select>
          <Select value={filters.role} onChange={(e) => setFilters({ ...filters, role: e.target.value })} aria-label="Target role">
            <option value="">Any target role</option>{profile?.target_roles.map((i) => <option key={i}>{i}</option>)}
          </Select>
          <Select value={filters.min_score} onChange={(e) => setFilters({ ...filters, min_score: e.target.value })} aria-label="Minimum score">
            <option value="0">Any score</option><option value="40">40+</option><option value="60">60+</option><option value="75">75+ (strong)</option>
          </Select>
          {hasFilters && <Button variant="ghost" size="sm" onClick={() => { setFilters({ industry: "", location: "", stage: "", role: "", min_score: "0" }); setQ(""); }}>Clear</Button>}
        </div>
      </Card>

      {error && <ErrorState message={error} onRetry={reload} />}
      {loading && !data && <div className="space-y-3">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-40 w-full" />)}</div>}

      {data && data.total === 0 && !hasFilters && (
        profileEmpty ? (
          <EmptyState icon={<Compass />} title="Tell us about yourself first" description="Upload your resume or add skills, target roles and industries — then we'll rank founders for you."
            action={<Button asChild><Link href="/onboarding">Set up profile</Link></Button>} />
        ) : (
          <EmptyState icon={<Sparkles />} title="No recommendations yet" description="Run the matching engine to rank every founder in the database against your profile."
            action={<Button onClick={recompute} loading={recomputing}>Find my matches</Button>} />
        )
      )}
      {data && results.length === 0 && hasFilters && (
        <EmptyState icon={<Search />} title="No founders match these filters" description="Try widening the filters or lowering the minimum score." />
      )}

      <div className={cn("space-y-3", loading && "opacity-60")}>
        {results.map((m) => <MatchCard key={m.founder.id} m={m} weights={data!.weights} />)}
      </div>
    </div>
  );
}

export default function Page() {
  return <Suspense><Discover /></Suspense>;
}
