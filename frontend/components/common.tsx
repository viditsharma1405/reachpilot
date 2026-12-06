"use client";

import { AlertCircle, BadgeCheck, CircleHelp, CircleDashed, X } from "lucide-react";
import { useState, type KeyboardEvent, type ReactNode } from "react";

import { Badge, Button } from "@/components/ui";
import { avatarColor, cn, initials, scoreTone } from "@/lib/utils";
import type { OutreachStatus } from "@/types";

export function Avatar({ name, size = "md", className }: { name: string; size?: "sm" | "md" | "lg"; className?: string }) {
  const sizes = { sm: "size-7 text-[11px]", md: "size-9 text-[13px]", lg: "size-14 text-lg" };
  return (
    <div className={cn("flex shrink-0 items-center justify-center rounded-full font-semibold", avatarColor(name), sizes[size], className)}>
      {initials(name)}
    </div>
  );
}

export function ScoreRing({ score, size = 52 }: { score: number; size?: number }) {
  const r = (size - 6) / 2;
  const c = 2 * Math.PI * r;
  const tone = scoreTone(score);
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }} title={`${tone.label}: ${score}/100`}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} strokeWidth={5} className="fill-none stroke-slate-100" />
        <circle cx={size / 2} cy={size / 2} r={r} strokeWidth={5} strokeLinecap="round" className={cn("fill-none transition-all", tone.ring)}
          strokeDasharray={c} strokeDashoffset={c * (1 - score / 100)} />
      </svg>
      <div className={cn("absolute inset-0 flex items-center justify-center text-[13px] font-semibold tabular-nums", tone.text)}>
        {Math.round(score)}
      </div>
    </div>
  );
}

export function ScoreBar({ label, value, weight, hint }: { label: string; value: number; weight?: number; hint?: string }) {
  return (
    <div title={hint}>
      <div className="mb-1 flex justify-between text-[12px]">
        <span className="text-muted-foreground">{label}{weight !== undefined && <span className="ml-1 text-muted-foreground/60">×{weight}</span>}</span>
        <span className="font-medium tabular-nums">{Math.round(value)}</span>
      </div>
      <div className="h-1.5 overflow-hidden rounded-full bg-slate-100">
        <div className={cn("h-full rounded-full", value >= 70 ? "bg-emerald-500" : value >= 45 ? "bg-indigo-500" : "bg-slate-400")} style={{ width: `${value}%` }} />
      </div>
    </div>
  );
}

const STATUS: Record<OutreachStatus, { label: string; tone: "neutral" | "indigo" | "green" | "amber" | "red" | "sky" | "violet" }> = {
  draft: { label: "Draft", tone: "neutral" },
  approved: { label: "Approved", tone: "indigo" },
  sent_test: { label: "Sent (test)", tone: "sky" },
  replied: { label: "Replied", tone: "green" },
  follow_up: { label: "Follow-up", tone: "amber" },
  rejected: { label: "Rejected", tone: "red" },
};
export const STATUS_LABEL = Object.fromEntries(Object.entries(STATUS).map(([k, v]) => [k, v.label])) as Record<OutreachStatus, string>;

export function StatusBadge({ status }: { status: OutreachStatus }) {
  const s = STATUS[status] ?? { label: status, tone: "neutral" as const };
  return <Badge tone={s.tone}>{s.label}</Badge>;
}

export function VerificationBadge({ status }: { status: string }) {
  if (status === "verified")
    return <Badge tone="green" title="Confirmed against the cited public sources"><BadgeCheck className="size-3" />Verified</Badge>;
  if (status === "partially_verified")
    return <Badge tone="amber" title="Some details come from a single source or sources disagree"><CircleHelp className="size-3" />Partially verified</Badge>;
  return <Badge tone="neutral"><CircleDashed className="size-3" />Unverified</Badge>;
}

export function EmailStatusBadge({ status }: { status: string }) {
  const map: Record<string, { l: string; t: "green" | "neutral" | "amber" | "indigo" }> = {
    verified: { l: "Email verified", t: "green" },
    public_listed: { l: "Public email", t: "indigo" },
    pattern_unverified: { l: "Pattern guess", t: "amber" },
    pattern_evidence: { l: "Email format known", t: "amber" },
    not_found: { l: "No public email", t: "neutral" },
  };
  const m = map[status] ?? map.not_found;
  return <Badge tone={m.t}>{m.l}</Badge>;
}

export function Missing({ children = "Not publicly available" }: { children?: ReactNode }) {
  return <span className="text-[13px] italic text-muted-foreground/80">{children}</span>;
}

export function EmptyState({ icon, title, description, action }: { icon: ReactNode; title: string; description: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-dashed bg-white px-6 py-14 text-center">
      <div className="mb-3 flex size-11 items-center justify-center rounded-full bg-indigo-50 text-indigo-600 [&_svg]:size-5">{icon}</div>
      <h3 className="text-[15px] font-semibold">{title}</h3>
      <p className="mt-1 max-w-sm text-[13px] text-muted-foreground">{description}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-[13px] text-red-800">
      <AlertCircle className="mt-0.5 size-4 shrink-0" />
      <div className="flex-1">{message}</div>
      {onRetry && <Button size="sm" variant="secondary" onClick={onRetry}>Retry</Button>}
    </div>
  );
}

/** Chip-style multi-value input with optional suggestions. */
export function TagInput({ value, onChange, placeholder, suggestions = [] }: {
  value: string[]; onChange: (v: string[]) => void; placeholder?: string; suggestions?: string[];
}) {
  const [draft, setDraft] = useState("");
  const add = (raw: string) => {
    const v = raw.trim();
    if (v && !value.some((x) => x.toLowerCase() === v.toLowerCase())) onChange([...value, v]);
    setDraft("");
  };
  const onKey = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter" || e.key === ",") { e.preventDefault(); add(draft); }
    if (e.key === "Backspace" && !draft && value.length) onChange(value.slice(0, -1));
  };
  const open = suggestions.filter((s) => !value.some((v) => v.toLowerCase() === s.toLowerCase()) && (!draft || s.toLowerCase().includes(draft.toLowerCase()))).slice(0, 8);
  return (
    <div>
      <div className="flex min-h-9 flex-wrap items-center gap-1.5 rounded-md border border-input bg-white px-2 py-1.5 shadow-sm focus-within:border-primary focus-within:ring-2 focus-within:ring-ring/40">
        {value.map((v) => (
          <span key={v} className="inline-flex items-center gap-1 rounded bg-indigo-50 px-1.5 py-0.5 text-[12.5px] text-indigo-800">
            {v}
            <button type="button" onClick={() => onChange(value.filter((x) => x !== v))} className="text-indigo-400 hover:text-indigo-700" aria-label={`Remove ${v}`}>
              <X className="size-3" />
            </button>
          </span>
        ))}
        <input value={draft} onChange={(e) => setDraft(e.target.value)} onKeyDown={onKey} onBlur={() => draft && add(draft)}
          placeholder={value.length ? "" : placeholder} className="min-w-[120px] flex-1 bg-transparent px-1 text-sm outline-none placeholder:text-muted-foreground/70" />
      </div>
      {open.length > 0 && (
        <div className="mt-1.5 flex flex-wrap gap-1">
          {open.map((s) => (
            <button type="button" key={s} onClick={() => add(s)} className="rounded-full border border-dashed px-2 py-0.5 text-[12px] text-muted-foreground hover:border-primary hover:text-primary">
              + {s}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="page-title">{title}</h1>
        {subtitle && <p className="page-subtitle">{subtitle}</p>}
      </div>
      {actions && <div className="flex items-center gap-2">{actions}</div>}
    </div>
  );
}
