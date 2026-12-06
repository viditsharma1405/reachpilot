"use client";

import { ArrowLeft, Check, CheckCircle2, ChevronDown, Copy, ExternalLink, FlaskConical, Info, RefreshCw, Save, Send, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { toast } from "sonner";

import { Avatar, ErrorState, STATUS_LABEL, StatusBadge } from "@/components/common";
import { Alert, Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Label, Modal, Select, Skeleton, Textarea } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { useApi } from "@/lib/hooks";
import { useUnsavedWarning } from "@/lib/use-unsaved-warning";
import { cn, formatDate } from "@/lib/utils";
import type { Outreach, OutreachStatus, SystemStatus } from "@/types";

const EDITABLE: OutreachStatus[] = ["draft", "approved", "rejected"];
const NEXT_STATUSES: Partial<Record<OutreachStatus, OutreachStatus[]>> = {
  sent_test: ["replied", "follow_up", "rejected"],
  follow_up: ["replied", "rejected"],
  replied: ["follow_up", "rejected"],
  rejected: ["draft"],
};

const EVENT_LABEL: Record<string, string> = {
  generated: "Draft generated", regenerated: "Regenerated", edited: "Edited", approved: "Approved",
  sent_test: "Test email sent", send_failed: "Send failed", status_changed: "Status changed", note: "Note added",
};

function words(s: string) {
  return (s.match(/\b[\w'’-]+\b/g) || []).length;
}

export default function EmailPage() {
  const { id } = useParams<{ id: string }>();
  const { data: o, setData, error, loading, reload } = useApi<Outreach>(`/api/emails/${id}`);
  const { data: sys } = useApi<SystemStatus>("/api/system/status");
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [tone, setTone] = useState("warm");
  const [preview, setPreview] = useState(false);
  const [ack, setAck] = useState(false);
  const [showFacts, setShowFacts] = useState(false);
  const [note, setNote] = useState("");

  useEffect(() => {
    if (o) { setSubject(o.subject); setBody(o.body); }
  }, [o]);

  // Hooks must run before any early return.
  useUnsavedWarning(!!o && (subject !== "" || body !== "") && (subject !== o.subject || body !== o.body));

  if (error) return <ErrorState message={error} onRetry={reload} />;
  if (loading || !o) return <div className="grid gap-6 lg:grid-cols-[1fr_340px]"><Skeleton className="h-[520px]" /><Skeleton className="h-80" /></div>;

  const editable = EDITABLE.includes(o.status);
  const dirty = subject !== o.subject || body !== o.body;
  const wc = words(body);

  async function run<T>(key: string, fn: () => Promise<T>, ok?: string) {
    setBusy(key);
    try {
      const r = await fn();
      if (ok) toast.success(ok);
      return r;
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Something went wrong");
    } finally {
      setBusy(null);
    }
  }

  const save = () => run("save", async () => setData(await api<Outreach>(`/api/emails/${o.id}`, { method: "PUT", body: { subject, body } })), "Draft saved");
  const approve = () => run("approve", async () => {
    if (dirty) await api(`/api/emails/${o.id}`, { method: "PUT", body: { subject, body } });
    setData(await api<Outreach>(`/api/emails/${o.id}/approve`, { method: "POST" }));
  }, "Approved — ready to send a test");
  const regenerate = () => {
    if (dirty && !confirm("Discard your edits and regenerate?")) return;
    return run("regen", async () => setData(await api<Outreach>("/api/emails/generate", { method: "POST", body: { founder_id: o.founder_id, regenerate: true, tone } })), "New draft generated");
  };
  const approvedOrLater = ["approved", "sent_test", "follow_up", "replied"].includes(o.status) && !dirty;
  // Opens a Gmail compose window with subject + body filled and NO recipient: the user decides
  // whether and to whom to send, from their own account. ReachPilot itself never emails founders.
  const gmailUrl = `https://mail.google.com/mail/?view=cm&fs=1&su=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;

  const copy = async () => {
    await navigator.clipboard.writeText(`Subject: ${subject}\n\n${body}`);
    toast.success("Copied to clipboard");
  };
  const send = () => run("send", async () => {
    const r = await api<{ ok: boolean; message: string; outreach: Outreach }>(`/api/emails/${o.id}/send-test`, { method: "POST" });
    setData(r.outreach);
    setPreview(false);
    setAck(false);
    if (r.ok) toast.success(`Test email sent · ${r.message}`);
    else toast.error(`Send failed: ${r.message}`);
  });
  const setStatus = (status: OutreachStatus) => run("status", async () => {
    setData(await api<Outreach>(`/api/outreach/${o.id}/status`, { method: "PUT", body: { status, note } }));
    setNote("");
  }, `Marked as ${STATUS_LABEL[status]}`);

  return (
    <div>
      <Link href="/outreach" className="mb-4 inline-flex items-center gap-1 text-[13px] text-muted-foreground hover:text-foreground"><ArrowLeft className="size-3.5" />All outreach</Link>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Avatar name={o.founder_name} />
          <div>
            <div className="flex items-center gap-2"><h1 className="text-lg font-semibold">Email to {o.founder_name}</h1><StatusBadge status={o.status} /></div>
            <div className="text-[13px] text-muted-foreground">{o.founder_designation} · {o.startup_name} · <Link className="text-primary hover:underline" href={`/founders/${o.founder_id}`}>View profile</Link></div>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" size="sm" onClick={copy}><Copy />Copy</Button>
          {approvedOrLater ? (
            <Button variant="secondary" size="sm" asChild>
              <a href={gmailUrl} target="_blank" rel="noopener noreferrer" title="Opens a Gmail draft with no recipient. You choose whether to send it.">
                <ExternalLink />Open in Gmail
              </a>
            </Button>
          ) : (
            <Button variant="secondary" size="sm" disabled title="Approve the email first"><ExternalLink />Open in Gmail</Button>
          )}
          {editable && <Button variant="secondary" size="sm" onClick={save} disabled={!dirty} loading={busy === "save"}><Save />Save draft</Button>}
          {editable && o.status !== "approved" && <Button size="sm" onClick={approve} loading={busy === "approve"}><Check />Approve</Button>}
          {(o.status === "approved" || o.status === "follow_up") && !dirty && (
            <Button size="sm" variant="success" onClick={() => setPreview(true)}><Send />Send test email</Button>
          )}
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
        <div className="space-y-4">
          {o.error_detail && <Alert tone="red" title="Last send attempt failed">{o.error_detail}</Alert>}
          {o.status === "approved" && dirty && <Alert tone="amber">You&apos;ve edited an approved email — save or approve again before sending.</Alert>}
          <Card>
            <CardContent className="space-y-4">
              <div>
                <Label htmlFor="subject">Subject</Label>
                <Input id="subject" value={subject} disabled={!editable} onChange={(e) => setSubject(e.target.value)} maxLength={200} />
              </div>
              <div>
                <div className="mb-1.5 flex items-center justify-between">
                  <Label htmlFor="body" className="mb-0">Body</Label>
                  <span className={cn("text-[12px] tabular-nums", wc >= 80 && wc <= 130 ? "text-emerald-700" : "text-amber-700")}>
                    {wc} words · aim for 80–130
                  </span>
                </div>
                <Textarea id="body" value={body} disabled={!editable} onChange={(e) => setBody(e.target.value)} rows={16} className="font-[450] leading-relaxed" />
              </div>
              {editable && (
                <div className="flex flex-wrap items-center gap-2 border-t pt-4">
                  <span className="text-[12.5px] text-muted-foreground">Regenerate with tone</span>
                  <Select value={tone} onChange={(e) => setTone(e.target.value)} className="h-8 text-[13px]">
                    <option value="warm">Warm</option><option value="direct">Direct</option><option value="formal">Formal</option>
                  </Select>
                  <Button size="sm" variant="secondary" onClick={regenerate} loading={busy === "regen"}><RefreshCw />Regenerate</Button>
                </div>
              )}
            </CardContent>
          </Card>

          {NEXT_STATUSES[o.status] && (
            <Card>
              <CardHeader><div><CardTitle>What happened next?</CardTitle><CardDescription>Replies aren&apos;t tracked automatically — record them here.</CardDescription></div></CardHeader>
              <CardContent className="space-y-3">
                <Input placeholder="Optional note (e.g. 'Asked for my resume')" value={note} onChange={(e) => setNote(e.target.value)} />
                <div className="flex flex-wrap gap-2">
                  {NEXT_STATUSES[o.status]!.map((s) => (
                    <Button key={s} size="sm" variant={s === "rejected" ? "danger" : "secondary"} onClick={() => setStatus(s)} loading={busy === "status"}>
                      Mark as {STATUS_LABEL[s]}
                    </Button>
                  ))}
                </div>
              </CardContent>
            </Card>
          )}
        </div>

        <div className="space-y-4">
          <Card>
            <CardHeader><div><CardTitle>Why this email</CardTitle><CardDescription>
              {o.generation_method.startsWith("llm") ? `Written by ${o.generation_method.replace("llm:", "")} from your fact sheet, then fact-checked.` : "Assembled from your fact sheet (template mode)."}
            </CardDescription></div></CardHeader>
            <CardContent className="space-y-3">
              <ul className="space-y-1.5">
                {o.personalization.map((p) => <li key={p} className="flex gap-2 text-[13px]"><CheckCircle2 className="mt-0.5 size-3.5 shrink-0 text-emerald-600" />{p}</li>)}
              </ul>
              {o.generation_warnings.map((w) => <div key={w} className="flex gap-2 text-[12.5px] text-amber-800"><TriangleAlert className="mt-0.5 size-3.5 shrink-0" />{w}</div>)}
              <button onClick={() => setShowFacts(!showFacts)} className="flex items-center gap-1 text-[12px] font-medium text-muted-foreground hover:text-foreground">
                <ChevronDown className={cn("size-3.5 transition-transform", showFacts && "rotate-180")} />Fact sheet the AI was allowed to use ({o.facts_used.length})
              </button>
              {showFacts && (
                <ol className="space-y-1 rounded-md border bg-slate-50 p-3 text-[11.5px] leading-snug text-slate-600">
                  {o.facts_used.map((f, i) => <li key={i}><span className="text-slate-400">[{i + 1}]</span> {f}</li>)}
                </ol>
              )}
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>Timeline</CardTitle></CardHeader>
            <CardContent>
              <ol className="relative space-y-4 border-l pl-4">
                {[...o.events].reverse().map((e) => (
                  <li key={e.id} className="text-[12.5px]">
                    <span className="absolute -left-[5px] mt-1 size-2.5 rounded-full border-2 border-white bg-indigo-400" />
                    <div className="font-medium">{EVENT_LABEL[e.event_type] ?? e.event_type}{e.event_type === "status_changed" && e.to_status ? ` → ${STATUS_LABEL[e.to_status as OutreachStatus] ?? e.to_status}` : ""}</div>
                    {e.detail && <div className="text-muted-foreground">{e.detail}</div>}
                    <div className="text-[11px] text-muted-foreground/80">{formatDate(e.created_at)}</div>
                  </li>
                ))}
              </ol>
            </CardContent>
          </Card>
          <div className="flex items-start gap-2 rounded-md border border-amber-200 bg-amber-50 p-3 text-[12px] text-amber-900">
            <FlaskConical className="mt-0.5 size-3.5 shrink-0" />
            Test mode is on. Sends go to {sys?.test_recipient_masked ?? "your configured test inbox"} via {sys?.email_backend === "smtp" ? "SMTP" : "the local outbox (file backend)"} — never to {o.founder_name}.
          </div>
        </div>
      </div>

      <Modal open={preview} onClose={() => setPreview(false)} wide title="Preview test send" description="Exactly what will be delivered. Review it, then confirm."
        footer={<>
          <Button variant="secondary" onClick={() => setPreview(false)}>Cancel</Button>
          <Button variant="success" onClick={send} disabled={!ack || !sys?.test_recipient_configured} loading={busy === "send"}><Send />Send test</Button>
        </>}>
        {!sys?.test_recipient_configured && <Alert tone="red" className="mb-3" title="No test recipient configured">Set TEST_RECIPIENT on the server to enable test sends.</Alert>}
        <div className="overflow-hidden rounded-md border text-[13px]">
          <div className="space-y-1 border-b bg-slate-50 px-4 py-3">
            <div><span className="inline-block w-16 text-muted-foreground">To</span><span className="font-medium">{sys?.test_recipient_masked ?? "—"}</span> <Badge tone="amber" className="ml-1">your test inbox</Badge></div>
            <div><span className="inline-block w-16 text-muted-foreground">Intended</span>{o.founder_name} ({o.startup_name}) — <span className="text-muted-foreground">not contacted</span></div>
            <div><span className="inline-block w-16 text-muted-foreground">Subject</span>[ReachPilot TEST] {o.subject}</div>
          </div>
          <pre className="whitespace-pre-wrap px-4 py-3 font-sans leading-relaxed">{o.body}</pre>
        </div>
        <label className="mt-4 flex items-start gap-2 text-[13px]">
          <input type="checkbox" checked={ack} onChange={(e) => setAck(e.target.checked)} className="mt-0.5" />
          I&apos;ve reviewed this email. Send it to my test inbox only.
        </label>
        <p className="mt-2 flex items-center gap-1 text-[11.5px] text-muted-foreground"><Info className="size-3" />The server enforces the test recipient; the founder&apos;s address is never used.</p>
      </Modal>
    </div>
  );
}
