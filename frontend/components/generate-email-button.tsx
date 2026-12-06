"use client";

import { ArrowUpRight, Sparkles } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { Button, type ButtonProps } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import type { Outreach, OutreachStatus } from "@/types";

export function GenerateEmailButton({ founderId, outreachId, outreachStatus, size = "sm", variant }: {
  founderId: number; outreachId: number | null; outreachStatus?: OutreachStatus | null; size?: ButtonProps["size"]; variant?: ButtonProps["variant"];
}) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);

  if (outreachId) {
    return (
      <Button size={size} variant={variant ?? "secondary"} asChild>
        <Link href={`/emails/${outreachId}`}>{outreachStatus === "draft" ? "Continue draft" : "Open email"}<ArrowUpRight /></Link>
      </Button>
    );
  }

  async function go() {
    setBusy(true);
    try {
      const o = await api<Outreach>("/api/emails/generate", { method: "POST", body: { founder_id: founderId } });
      router.push(`/emails/${o.id}`);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not generate the email");
      setBusy(false);
    }
  }
  return (
    <Button size={size} variant={variant} onClick={go} loading={busy}>
      {!busy && <Sparkles />}{busy ? "Writing…" : "Generate email"}
    </Button>
  );
}
