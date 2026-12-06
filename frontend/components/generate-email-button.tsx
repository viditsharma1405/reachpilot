"use client";

import { ArrowUpRight, Sparkles, Users } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { toast } from "sonner";

import { Button, Modal, type ButtonProps } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import type { Outreach, OutreachStatus } from "@/types";

export function GenerateEmailButton({ founderId, outreachId, outreachStatus, size = "sm", variant }: {
  founderId: number; outreachId: number | null; outreachStatus?: OutreachStatus | null; size?: ButtonProps["size"]; variant?: ButtonProps["variant"];
}) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [sameCompany, setSameCompany] = useState<string | null>(null);
  const [elapsed, setElapsed] = useState(0);

  useEffect(() => {
    if (!busy) return;
    setElapsed(0);
    const t = setInterval(() => setElapsed((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, [busy]);
  // Honest stage labels: the server builds the fact sheet, calls the model, then fact-checks.
  const stage = elapsed < 2 ? "Building fact sheet…" : elapsed < 8 ? `Writing… ${elapsed}s` : `Fact-checking… ${elapsed}s`;

  if (outreachId) {
    return (
      <Button size={size} variant={variant ?? "secondary"} asChild>
        <Link href={`/emails/${outreachId}`}>{outreachStatus === "draft" ? "Continue draft" : "Open email"}<ArrowUpRight /></Link>
      </Button>
    );
  }

  async function go(confirmSameCompany = false) {
    setBusy(true);
    try {
      const o = await api<Outreach>("/api/emails/generate", {
        method: "POST", body: { founder_id: founderId, confirm_same_company: confirmSameCompany },
      });
      router.push(`/emails/${o.id}`);
    } catch (e) {
      // 428: you've already written to a co-founder of this startup — ask before continuing.
      if (e instanceof ApiError && e.status === 428) setSameCompany(e.message);
      else toast.error(e instanceof ApiError ? e.message : "Could not generate the email");
      setBusy(false);
    }
  }

  return (
    <>
      <Button size={size} variant={variant} onClick={() => go()} loading={busy}>
        {!busy && <Sparkles />}{busy ? stage : "Generate email"}
      </Button>
      <Modal open={!!sameCompany} onClose={() => setSameCompany(null)} title="Same startup, different founder"
        footer={<>
          <Button variant="secondary" onClick={() => setSameCompany(null)}>Cancel</Button>
          <Button variant="secondary" onClick={() => { setSameCompany(null); go(true); }}>Write anyway</Button>
        </>}>
        <div className="flex gap-3 text-[13.5px] leading-relaxed text-slate-700">
          <Users className="mt-0.5 size-5 shrink-0 text-amber-600" />
          <p>{sameCompany} <span className="text-muted-foreground">Usually it&apos;s better to wait for a reply from the first founder.</span></p>
        </div>
      </Modal>
    </>
  );
}
