"use client";

import { ArrowRight, Check, PencilLine } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorState } from "@/components/common";
import { ProfileEditor, toUpdatePayload } from "@/components/profile-editor";
import { ResumeUpload } from "@/components/resume-upload";
import { Alert, Button, Card, CardContent, Skeleton } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { useApi } from "@/lib/hooks";
import { cn } from "@/lib/utils";
import type { Profile } from "@/types";

const STEPS = ["Add your background", "Review & edit", "Find founders"];

export default function Onboarding() {
  const router = useRouter();
  const { data: profile, setData, error, loading, reload } = useApi<Profile>("/api/profile");
  const [step, setStep] = useState(0);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [method, setMethod] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function finish() {
    if (!profile) return;
    if (!profile.name.trim()) return toast.error("Please add your name.");
    if (!profile.skills.length && !profile.target_roles.length && !profile.preferred_industries.length)
      return toast.error("Add at least a few skills, a target role or an industry so we can match you.");
    setSaving(true);
    try {
      await api("/api/profile", { method: "PUT", body: toUpdatePayload(profile) });
      setStep(2);
      await api("/api/matching/recommendations", { method: "POST" });
      router.push("/discover?fresh=1");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not save your profile.");
      setSaving(false);
    }
  }

  return (
    <div className="mx-auto max-w-3xl">
      <div className="mb-8">
        <h1 className="page-title">Let&apos;s set up your profile</h1>
        <p className="page-subtitle">We use only what you give us — nothing is invented, and you can edit everything.</p>
        <ol className="mt-6 flex items-center gap-3">
          {STEPS.map((s, i) => (
            <li key={s} className="flex items-center gap-2 text-[13px]">
              <span className={cn("flex size-6 items-center justify-center rounded-full border text-[12px] font-medium",
                i < step ? "border-emerald-500 bg-emerald-500 text-white" : i === step ? "border-primary bg-primary text-white" : "bg-white text-muted-foreground")}>
                {i < step ? <Check className="size-3.5" /> : i + 1}
              </span>
              <span className={i === step ? "font-medium" : "text-muted-foreground"}>{s}</span>
              {i < STEPS.length - 1 && <span className="mx-1 h-px w-8 bg-border" />}
            </li>
          ))}
        </ol>
      </div>

      {error && <ErrorState message={error} onRetry={reload} />}
      {loading && <Skeleton className="h-64 w-full" />}

      {profile && step === 0 && (
        <div className="space-y-4">
          <ResumeUpload onParsed={(r) => { setData(r.profile); setWarnings(r.warnings); setMethod(r.extraction_method); setStep(1); }} />
          <div className="flex items-center gap-3 text-[12px] text-muted-foreground"><span className="h-px flex-1 bg-border" />or<span className="h-px flex-1 bg-border" /></div>
          <Card>
            <CardContent className="flex items-center justify-between gap-4">
              <div>
                <div className="text-sm font-medium">Fill it in manually</div>
                <div className="text-[13px] text-muted-foreground">No resume handy? Add your skills, projects and preferences yourself.</div>
              </div>
              <Button variant="secondary" onClick={() => setStep(1)}><PencilLine />Enter manually</Button>
            </CardContent>
          </Card>
        </div>
      )}

      {profile && step === 1 && (
        <div className="space-y-5">
          {method && (
            <Alert tone="green" title="We extracted your profile — please review it">
              {method === "heuristic" ? "Rule-based extraction was used (no AI provider available)." : `${method.replace(/^llm:/, "").replace("+grounding", "")} structured your resume; anything it suggested that isn't in your PDF was discarded.`}
            </Alert>
          )}
          {warnings.map((w) => <Alert key={w} tone="amber">{w}</Alert>)}
          <ProfileEditor value={profile} onChange={setData} />
          <div className="sticky bottom-0 -mx-4 flex items-center justify-between border-t bg-white/90 px-4 py-3 backdrop-blur md:mx-0 md:rounded-lg md:border">
            <Button variant="ghost" onClick={() => setStep(0)}>Back</Button>
            <Button onClick={finish} loading={saving}>Save & find founders <ArrowRight /></Button>
          </div>
        </div>
      )}

      {step === 2 && (
        <Card><CardContent className="py-14 text-center">
          <div className="mx-auto size-10 animate-spin rounded-full border-2 border-primary border-t-transparent" />
          <div className="mt-4 font-medium">Ranking founders for you…</div>
          <div className="mt-1 text-[13px] text-muted-foreground">Comparing your skills, interests, target roles and experience with every startup in the database.</div>
        </CardContent></Card>
      )}
    </div>
  );
}
