"use client";

import { ArrowRight, Building2, CheckCheck, Compass, FileEdit, Mail, MessageSquareReply, Send, Sparkles, Users } from "lucide-react";
import Link from "next/link";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { Avatar, ErrorState, PageHeader, ScoreRing } from "@/components/common";
import { Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Progress, Skeleton } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { useApi } from "@/lib/hooks";
import { timeAgo } from "@/lib/utils";
import type { DashboardStats } from "@/types";

function Stat({ icon, label, value, hint }: { icon: React.ReactNode; label: string; value: number; hint?: string }) {
  return (
    <Card>
      <CardContent className="p-4">
        <div className="flex items-center gap-2 text-[12.5px] text-muted-foreground [&_svg]:size-4">{icon}{label}</div>
        <div className="mt-2 text-2xl font-semibold tabular-nums tracking-tight">{value}</div>
        {hint && <div className="mt-0.5 text-[11.5px] text-muted-foreground">{hint}</div>}
      </CardContent>
    </Card>
  );
}

const FUNNEL = [
  { key: "emails_generated", label: "Generated" },
  { key: "approved_total", label: "Approved" },
  { key: "sent_total", label: "Sent (test)" },
  { key: "replied", label: "Replied" },
] as const;

export default function Dashboard() {
  const { user } = useAuth();
  const { data: s, error, loading, reload } = useApi<DashboardStats>("/api/dashboard/stats");

  if (error) return <ErrorState message={error} onRetry={reload} />;
  if (loading || !s) return <div className="space-y-4"><Skeleton className="h-10 w-72" /><div className="grid grid-cols-2 gap-4 md:grid-cols-4">{[...Array(8)].map((_, i) => <Skeleton key={i} className="h-24" />)}</div></div>;

  const sentTotal = s.sent_test; // every email with a recorded test send, whatever its later status
  const approvedTotal = s.approved + sentTotal;
  const funnelValues = { emails_generated: s.emails_generated, approved_total: approvedTotal, sent_total: sentTotal, replied: s.replied };
  const funnel = FUNNEL.map((f) => ({ name: f.label, value: funnelValues[f.key] }));
  const firstName = user?.full_name.split(" ")[0];
  const nextStep = s.profile_completeness < 50
    ? { title: "Complete your profile", body: "Upload a resume or add skills and target roles so we can match you.", href: "/onboarding", cta: "Set up profile" }
    : s.recommended_founders === 0
      ? { title: "Find your matches", body: "Run the matching engine across the startup database.", href: "/discover", cta: "Discover founders" }
      : s.emails_generated === 0
        ? { title: "Write your first email", body: `You have ${s.strong_matches} strong matches waiting.`, href: "/discover", cta: "Pick a founder" }
        : s.drafts > 0
          ? { title: `Review ${s.drafts} draft${s.drafts > 1 ? "s" : ""}`, body: "Edit, approve and send a test to yourself.", href: "/outreach", cta: "Open outreach" }
          : { title: "Keep the momentum", body: "Record replies and follow-ups as they happen.", href: "/outreach", cta: "Open outreach" };

  return (
    <div>
      <PageHeader title={`Welcome back${firstName ? `, ${firstName}` : ""}`} subtitle="Here's where your outreach stands. All numbers are live from the database." />

      <Card className="mb-6 overflow-hidden border-indigo-100 bg-gradient-to-r from-indigo-50 to-white">
        <CardContent className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="flex size-9 items-center justify-center rounded-md bg-primary text-white"><Sparkles className="size-4" /></div>
            <div><div className="font-medium">{nextStep.title}</div><div className="text-[13px] text-muted-foreground">{nextStep.body}</div></div>
          </div>
          <Button asChild><Link href={nextStep.href}>{nextStep.cta}<ArrowRight /></Link></Button>
        </CardContent>
      </Card>

      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <Stat icon={<Building2 />} label="Startups in database" value={s.total_startups} />
        <Stat icon={<Users />} label="Founders" value={s.total_founders} hint={`${s.verified_founders} fully verified`} />
        <Stat icon={<Compass />} label="Recommended for you" value={s.recommended_founders} hint={`score ≥ 50 · ${s.strong_matches} strong (≥ 70)`} />
        <Stat icon={<Mail />} label="Emails generated" value={s.emails_generated} />
        <Stat icon={<FileEdit />} label="Drafts" value={s.drafts} />
        <Stat icon={<CheckCheck />} label="Approved" value={s.approved} hint="awaiting test send" />
        <Stat icon={<Send />} label="Test emails sent" value={s.sent_test} hint="to your test inbox only" />
        <Stat icon={<MessageSquareReply />} label="Follow-ups · replies" value={s.follow_ups + s.replied} hint={`${s.follow_ups} follow-up · ${s.replied} replied (manual)`} />
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader><div><CardTitle>Outreach funnel</CardTitle><CardDescription>Replies are recorded manually — there is no inbox integration.</CardDescription></div></CardHeader>
          <CardContent className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={funnel} margin={{ left: -20, right: 8, top: 8 }}>
                <XAxis dataKey="name" tickLine={false} axisLine={false} fontSize={12} />
                <YAxis allowDecimals={false} tickLine={false} axisLine={false} fontSize={12} />
                <Tooltip cursor={{ fill: "rgba(99,102,241,0.06)" }} contentStyle={{ fontSize: 12, borderRadius: 8 }} />
                <Bar dataKey="value" fill="#6366f1" radius={[4, 4, 0, 0]} maxBarSize={56} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
        <Card>
          <CardHeader><div><CardTitle>Profile strength</CardTitle><CardDescription>Better profiles get better matches.</CardDescription></div></CardHeader>
          <CardContent>
            <div className="text-3xl font-semibold tabular-nums">{s.profile_completeness}%</div>
            <Progress value={s.profile_completeness} className="mt-2" barClassName={s.profile_completeness >= 80 ? "bg-emerald-500" : undefined} />
            <Button variant="secondary" size="sm" className="mt-4" asChild><Link href="/profile">Edit profile</Link></Button>
          </CardContent>
        </Card>
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader><div><CardTitle>Top matches</CardTitle><CardDescription>Highest-scoring founders for your current profile.</CardDescription></div>
            <Button variant="ghost" size="sm" asChild><Link href="/discover">View all</Link></Button></CardHeader>
          <CardContent className="space-y-1 pt-3">
            {s.top_matches.length === 0 && <p className="py-6 text-center text-[13px] text-muted-foreground">No matches yet — run matching from Discover.</p>}
            {s.top_matches.map((m) => (
              <Link key={m.founder_id} href={`/founders/${m.founder_id}`} className="flex items-center gap-3 rounded-md p-2 hover:bg-muted">
                <Avatar name={m.name} size="sm" />
                <div className="min-w-0 flex-1"><div className="truncate text-[13.5px] font-medium">{m.name}</div><div className="truncate text-[12px] text-muted-foreground">{m.designation} · {m.company}</div></div>
                <ScoreRing score={m.score} size={38} />
              </Link>
            ))}
          </CardContent>
        </Card>
        <Card>
          <CardHeader><div><CardTitle>Recent activity</CardTitle></div></CardHeader>
          <CardContent className="space-y-3 pt-3">
            {s.recent_activity.length === 0 && <p className="text-[13px] text-muted-foreground">Nothing yet.</p>}
            {s.recent_activity.map((a) => (
              <Link key={a.id} href={`/emails/${a.outreach_id}`} className="block text-[12.5px] hover:text-primary">
                <span className="font-medium capitalize">{a.type.replace("_", " ")}</span> · {a.founder}
                <div className="text-[11.5px] text-muted-foreground">{timeAgo(a.at)}</div>
              </Link>
            ))}
          </CardContent>
        </Card>
      </div>

      <Card className="mt-6">
        <CardHeader><div><CardTitle>Database coverage</CardTitle><CardDescription>Startups by industry in the curated database.</CardDescription></div>
          <Button variant="ghost" size="sm" asChild><Link href="/startups">Browse database</Link></Button></CardHeader>
        <CardContent className="h-56">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={s.industry_breakdown} layout="vertical" margin={{ left: 40, right: 16 }}>
              <XAxis type="number" allowDecimals={false} tickLine={false} axisLine={false} fontSize={12} />
              <YAxis type="category" dataKey="industry" tickLine={false} axisLine={false} fontSize={12} width={110} />
              <Tooltip cursor={{ fill: "rgba(99,102,241,0.06)" }} contentStyle={{ fontSize: 12, borderRadius: 8 }} />
              <Bar dataKey="count" fill="#a5b4fc" radius={[0, 4, 4, 0]} maxBarSize={18} />
            </BarChart>
          </ResponsiveContainer>
        </CardContent>
      </Card>
    </div>
  );
}
