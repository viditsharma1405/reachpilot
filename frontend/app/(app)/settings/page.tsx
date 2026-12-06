"use client";

import { Cpu, Database, FlaskConical, Mail, UserRound } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { ErrorState, PageHeader } from "@/components/common";
import { Alert, Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Skeleton } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { useApi } from "@/lib/hooks";
import type { SystemStatus } from "@/types";

function Row({ label, children }: { label: string; children: ReactNode }) {
  return <div className="flex items-center justify-between py-2.5 text-[13.5px]"><span className="text-muted-foreground">{label}</span><span>{children}</span></div>;
}

export default function SettingsPage() {
  const { user, logout } = useAuth();
  const { data: s, error, loading, reload } = useApi<SystemStatus>("/api/system/status");
  return (
    <div className="max-w-3xl">
      <PageHeader title="Settings" subtitle="Your account and how this ReachPilot instance is configured." />
      <div className="space-y-6">
        <Card>
          <CardHeader><div className="flex gap-3"><UserRound className="mt-0.5 size-5 text-muted-foreground" /><div><CardTitle>Account</CardTitle></div></div></CardHeader>
          <CardContent className="divide-y pt-2">
            <Row label="Name">{user?.full_name}</Row>
            <Row label="Email">{user?.email}</Row>
            <Row label="Profile"><Button variant="link" asChild><Link href="/profile">Edit profile & resume</Link></Button></Row>
            <div className="pt-3"><Button variant="danger" size="sm" onClick={logout}>Log out</Button></div>
          </CardContent>
        </Card>

        {error && <ErrorState message={error} onRetry={reload} />}
        {loading && <Skeleton className="h-48" />}
        {s && (
          <>
            <Card>
              <CardHeader><div className="flex gap-3"><FlaskConical className="mt-0.5 size-5 text-amber-600" /><div><CardTitle>Email sending — test mode</CardTitle>
                <CardDescription>Configured on the server via environment variables. Credentials are never sent to the browser.</CardDescription></div></div></CardHeader>
              <CardContent className="divide-y pt-2">
                <Row label="Mode"><Badge tone="amber">Test mode (always on)</Badge></Row>
                <Row label="Test recipient">{s.test_recipient_configured ? s.test_recipient_masked : <Badge tone="red">Not configured</Badge>}</Row>
                <Row label="Delivery">{s.email_backend === "smtp" ? "SMTP" : "Local outbox (.eml files)"}</Row>
                <div className="pt-3"><Alert tone="neutral">The send endpoint ignores founder addresses entirely and refuses any test recipient on a startup&apos;s domain.</Alert></div>
              </CardContent>
            </Card>
            <Card>
              <CardHeader><div className="flex gap-3"><Cpu className="mt-0.5 size-5 text-muted-foreground" /><div><CardTitle>AI models</CardTitle><CardDescription>Free-tier providers tried in order; keys stay on the server. If all fail, fact-only templates are used.</CardDescription></div></div></CardHeader>
              <CardContent className="divide-y pt-2">
                <Row label="Writing & extraction">{s.llm_available
                  ? <span className="flex flex-wrap justify-end gap-1">{s.llm_chain.map((p, i) => <Badge key={p} tone={i === 0 ? "green" : "neutral"}>{i === 0 ? "Primary" : "Fallback"} · {p}</Badge>)}</span>
                  : <Badge>Fact-only templates (no provider)</Badge>}</Row>
                <Row label="Semantic similarity">{s.embeddings}</Row>
              </CardContent>
            </Card>
            <Card>
              <CardHeader><div className="flex gap-3"><Database className="mt-0.5 size-5 text-muted-foreground" /><div><CardTitle>System</CardTitle></div></div></CardHeader>
              <CardContent className="divide-y pt-2">
                <Row label="Database">{s.database === "ok" ? <Badge tone="green">Connected</Badge> : <Badge tone="red">Error</Badge>}</Row>
                <Row label="Data">Curated Indian startup database · <Link className="text-primary hover:underline" href="/startups">browse</Link></Row>
              </CardContent>
            </Card>
          </>
        )}
        <p className="flex items-center gap-1.5 text-[12px] text-muted-foreground"><Mail className="size-3.5" />ReachPilot never contacts founders during this assignment.</p>
      </div>
    </div>
  );
}
