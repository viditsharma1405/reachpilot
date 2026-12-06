"use client";

import { ArrowLeft, Building2, CalendarDays, ExternalLink, Globe, Link2 as Linkedin, Mail, MapPin, SearchCheck, ShieldAlert } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState, type ReactNode } from "react";

import { Avatar, EmailStatusBadge, ErrorState, Missing, ScoreBar, ScoreRing, StatusBadge, VerificationBadge } from "@/components/common";
import { GenerateEmailButton } from "@/components/generate-email-button";
import { Alert, Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Skeleton } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { useApi } from "@/lib/hooks";
import { scoreTone } from "@/lib/utils";
import type { EmailDiscovery, FounderDetail } from "@/types";

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="grid grid-cols-[130px_1fr] gap-3 py-2 text-[13.5px]">
      <div className="text-muted-foreground">{label}</div>
      <div>{children}</div>
    </div>
  );
}

function EmailDiscoveryPanel({ founderId, publicEmail, emailStatus }: { founderId: number; publicEmail: string | null; emailStatus: string }) {
  const [data, setData] = useState<EmailDiscovery | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  async function run() {
    setBusy(true);
    setErr(null);
    try {
      setData(await api<EmailDiscovery>(`/api/founders/${founderId}/email-discovery`));
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Lookup failed");
    } finally {
      setBusy(false);
    }
  }
  return (
    <Card>
      <CardHeader>
        <div><CardTitle>Contact</CardTitle><CardDescription>We never invent email addresses.</CardDescription></div>
        <EmailStatusBadge status={emailStatus} />
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="flex items-center gap-2 text-[13.5px]"><Mail className="size-4 text-muted-foreground" />
          {publicEmail ? <span className="font-medium">{publicEmail}</span> : <Missing>No publicly listed email</Missing>}
        </div>
        {!data && (
          <Button size="sm" variant="secondary" onClick={run} loading={busy}><SearchCheck />Run email discovery</Button>
        )}
        {err && <Alert tone="red">{err}</Alert>}
        {data && (
          <div className="space-y-3 text-[13px]">
            <div className="rounded-md border bg-slate-50 p-3">
              <div className="flex items-center justify-between">
                <span className="text-muted-foreground">Domain</span><span className="font-medium">{data.domain}</span>
              </div>
              <div className="mt-1.5 flex items-center justify-between">
                <span className="text-muted-foreground">MX record (live DNS)</span>
                <Badge tone={data.mx_status === "valid" ? "green" : "amber"}>{data.mx_status === "valid" ? "Accepts email" : data.mx_status.replace("_", " ")}</Badge>
              </div>
              {data.mx_records[0] && <div className="mt-1 truncate text-right text-[11.5px] text-muted-foreground">{data.mx_records[0]}</div>}
              {data.mail_provider && (
                <div className="mt-1.5 flex items-center justify-between">
                  <span className="text-muted-foreground">Mail provider</span><span>{data.mail_provider}</span>
                </div>
              )}
              <div className="mt-1.5 flex items-center justify-between">
                <span className="text-muted-foreground">Company email format</span>
                {data.pattern_evidence
                  ? <Badge tone={data.pattern_evidence.agreement === "consensus" ? "green" : "amber"} title={data.pattern_evidence.detail}>
                      {data.pattern_evidence.pattern}@ · {data.pattern_evidence.agreement}</Badge>
                  : <Badge>No public data</Badge>}
              </div>
              <div className="mt-1.5 flex items-center justify-between">
                <span className="text-muted-foreground">SMTP mailbox check</span>
                <Badge title="Needs a server with outbound port 25 open; off on this deployment">{data.smtp_verification === "disabled" ? "Off on this server" : data.smtp_verification}</Badge>
              </div>
            </div>
            {data.candidates.length > 0 && (
              <div>
                <div className="mb-1.5 flex items-center gap-1.5 text-[12px] font-medium text-amber-800"><ShieldAlert className="size-3.5" />Unverified pattern guesses</div>
                <ul className="divide-y rounded-md border">
                  {data.candidates.slice(0, 5).map((c) => (
                    <li key={c.address} className="flex items-center justify-between px-3 py-1.5">
                      <span className="font-mono text-[12px]">{c.address}</span>
                      <span className="text-[11px] text-muted-foreground" title={c.basis === "generic prior" ? "Heuristic prior, not a measured probability" : "Ranked by the company's published email format"}>
                        {c.basis === "generic prior" ? "prior" : "format"} {Math.round(c.prior_confidence * 100)}%
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            <p className="text-[12px] leading-relaxed text-muted-foreground">{data.note}</p>
            {data.pattern_evidence?.sources?.length ? (
              <div className="text-[11.5px] text-muted-foreground">Format sources:{" "}
                {data.pattern_evidence.sources.map((u, i) => (
                  <a key={u} href={u} target="_blank" rel="noreferrer" className="text-primary hover:underline">[{i + 1}]</a>
                ))}
              </div>
            ) : null}
          </div>
        )}
        <Alert tone="amber" className="text-[12px]">Test mode: sending never uses these addresses — test emails go only to your own inbox.</Alert>
      </CardContent>
    </Card>
  );
}

export default function FounderPage() {
  const { id } = useParams<{ id: string }>();
  const { data, error, loading, reload } = useApi<FounderDetail>(`/api/founders/${id}`);

  if (error) return <ErrorState message={error} onRetry={reload} />;
  if (loading || !data) return <div className="space-y-4"><Skeleton className="h-28 w-full" /><Skeleton className="h-72 w-full" /></div>;

  const { founder: f, startup: s, match: m, cofounders, outreach } = data;
  return (
    <div>
      <Link href="/discover" className="mb-4 inline-flex items-center gap-1 text-[13px] text-muted-foreground hover:text-foreground"><ArrowLeft className="size-3.5" />Back to discover</Link>

      <Card className="mb-6">
        <CardContent className="flex flex-col gap-5 sm:flex-row sm:items-center">
          <Avatar name={f.full_name} size="lg" />
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-xl font-semibold tracking-tight">{f.full_name}</h1>
              <VerificationBadge status={f.verification_status} />
              {outreach && <StatusBadge status={outreach.status} />}
            </div>
            <div className="mt-0.5 text-[14px] text-muted-foreground">{f.designation} at <span className="font-medium text-foreground">{s.name}</span></div>
            <div className="mt-2.5 flex flex-wrap gap-x-4 gap-y-1 text-[13px] text-muted-foreground">
              <span className="inline-flex items-center gap-1"><MapPin className="size-3.5" />{s.headquarters}</span>
              <a href={s.website} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 hover:text-primary"><Globe className="size-3.5" />{s.domain}</a>
              {f.linkedin_url ? (
                <a href={f.linkedin_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 hover:text-primary"><Linkedin className="size-3.5" />LinkedIn</a>
              ) : <span className="inline-flex items-center gap-1"><Linkedin className="size-3.5" /><Missing>LinkedIn URL not recorded</Missing></span>}
              <span className="inline-flex items-center gap-1"><CalendarDays className="size-3.5" />Verified {f.last_verified ?? "—"}</span>
            </div>
          </div>
          <div className="flex items-center gap-4">
            {m && <ScoreRing score={m.score} size={64} />}
            <GenerateEmailButton size="md" founderId={f.id} outreachId={outreach?.id ?? null} outreachStatus={outreach?.status} />
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
        <div className="space-y-6">
          <Card>
            <CardHeader><div><CardTitle>Why {f.full_name.split(" ")[0]} is relevant to you</CardTitle>
              <CardDescription>{m ? `${scoreTone(m.score).label} · computed from your current profile` : "Run matching from the Discover page to see your score."}</CardDescription></div></CardHeader>
            <CardContent>
              {m ? (
                <>
                  <ul className="space-y-2">
                    {m.reasons.map((r) => (
                      <li key={r} className="flex gap-2.5 text-[13.5px]">
                        <span className={`mt-1.5 size-1.5 shrink-0 rounded-full ${m.commonalities.includes(r) ? "bg-emerald-500" : "bg-indigo-400"}`} />{r}
                      </li>
                    ))}
                  </ul>
                  <div className="mt-5 grid gap-4 border-t pt-4 sm:grid-cols-4">
                    <ScoreBar label="Skills" value={m.components.skill} weight={data.weights.skill} />
                    <ScoreBar label="Industry" value={m.components.industry} weight={data.weights.industry} />
                    <ScoreBar label="Target role" value={m.components.role} weight={data.weights.role} />
                    <ScoreBar label="Experience" value={m.components.experience} weight={data.weights.experience} />
                  </div>
                  {m.components.commonality_bonus > 0 && <p className="mt-3 text-[12px] text-muted-foreground">+{m.components.commonality_bonus} bonus for shared background / preferred location.</p>}
                </>
              ) : <Button asChild variant="secondary"><Link href="/discover">Go to Discover</Link></Button>}
            </CardContent>
          </Card>

          <Card>
            <CardHeader><div><CardTitle>Professional background</CardTitle><CardDescription>From public sources only — see citations below.</CardDescription></div></CardHeader>
            <CardContent className="divide-y pt-2">
              <Row label="Summary">{f.background || <Missing />}</Row>
              <Row label="Education">{f.education.length ? f.education.join(" · ") : <Missing />}</Row>
              <Row label="Previously at">{f.previous_companies.length ? f.previous_companies.join(" · ") : <Missing />}</Row>
              {(f.hometown || f.activities.length > 0) && (
                <Row label="Personal">{[f.hometown && `From ${f.hometown}`, ...f.activities].filter(Boolean).join(" · ")}</Row>
              )}
              <Row label="Expertise">{f.expertise.length ? <div className="flex flex-wrap gap-1">{f.expertise.map((x) => <Badge key={x}>{x}</Badge>)}</div> : <Missing />}</Row>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><div className="flex gap-3"><Building2 className="mt-0.5 size-5 text-muted-foreground" /><div><CardTitle>{s.name}</CardTitle><CardDescription>{s.industry}{s.founded_year ? ` · founded ${s.founded_year}` : ""}{s.funding_stage ? ` · ${s.funding_stage}` : ""}</CardDescription></div></div></CardHeader>
            <CardContent className="space-y-4">
              <p className="text-[14px] leading-relaxed text-slate-700">{s.description}</p>
              <div className="flex flex-wrap gap-1">{s.tags.map((t) => <Badge key={t} tone="indigo">{t}</Badge>)}</div>
              <div>
                <div className="mb-1.5 text-[12px] font-medium text-muted-foreground">Publicly associated technology</div>
                <div className="flex flex-wrap gap-1">{s.technologies.length ? s.technologies.map((t) => <span key={t} className="rounded bg-slate-100 px-1.5 py-0.5 text-[12px]">{t}</span>) : <Missing />}</div>
              </div>
              {s.why_selected && <Alert tone="indigo" title="Why it's in our database">{s.why_selected}</Alert>}
            </CardContent>
          </Card>
        </div>

        <div className="space-y-6">
          <EmailDiscoveryPanel founderId={f.id} publicEmail={f.public_email} emailStatus={f.email_status} />
          {cofounders.length > 0 && (
            <Card>
              <CardHeader><CardTitle>Co-founders</CardTitle></CardHeader>
              <CardContent className="space-y-2">
                {cofounders.map((c) => (
                  <Link key={c.id} href={`/founders/${c.id}`} className="flex items-center gap-3 rounded-md p-1.5 hover:bg-muted">
                    <Avatar name={c.full_name} size="sm" />
                    <div><div className="text-[13.5px] font-medium">{c.full_name}</div><div className="text-[12px] text-muted-foreground">{c.designation}</div></div>
                  </Link>
                ))}
              </CardContent>
            </Card>
          )}
          <Card>
            <CardHeader><div><CardTitle>Sources</CardTitle><CardDescription>Where every fact on this page comes from.</CardDescription></div></CardHeader>
            <CardContent className="space-y-1.5">
              {Array.from(new Set(f.source_urls.concat(s.source_urls))).map((u) => (
                <a key={u} href={u} target="_blank" rel="noreferrer" className="flex items-start gap-1.5 break-all text-[12px] text-primary hover:underline">
                  <ExternalLink className="mt-0.5 size-3 shrink-0" />{u.replace(/^https?:\/\/(www\.)?/, "").slice(0, 70)}
                </a>
              ))}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
