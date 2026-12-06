"use client";

import { RefreshCw, Save } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorState, PageHeader } from "@/components/common";
import { ProfileEditor, toUpdatePayload } from "@/components/profile-editor";
import { ResumeUpload } from "@/components/resume-upload";
import { Alert, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Progress, Skeleton } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { useApi } from "@/lib/hooks";
import type { Profile } from "@/types";

const FIELD_LABEL: Record<string, string> = {
  name: "name", skills: "skills", education: "education", experience: "experience", projects: "projects",
  target_roles: "target roles", preferred_industries: "industries", interests: "interests", preferred_locations: "cities",
};

export default function ProfilePage() {
  const { data: profile, setData, error, loading, reload } = useApi<Profile>("/api/profile");
  const [saving, setSaving] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [warnings, setWarnings] = useState<string[]>([]);

  async function save(rematch: boolean) {
    if (!profile) return;
    setSaving(true);
    try {
      const p = await api<Profile>("/api/profile", { method: "PUT", body: toUpdatePayload(profile) });
      setData(p);
      setDirty(false);
      if (rematch) {
        await api("/api/matching/recommendations", { method: "POST" });
        toast.success("Profile saved and recommendations refreshed");
      } else toast.success("Profile saved", { description: "Use “Save & re-match” to refresh your recommendations." });
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Save failed");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div>
      <PageHeader title="My profile" subtitle="Everything here is used for matching and for writing your emails."
        actions={<>
          <Button variant="secondary" onClick={() => save(false)} loading={saving} disabled={!dirty}><Save />Save</Button>
          <Button onClick={() => save(true)} loading={saving}><RefreshCw />Save & re-match</Button>
        </>} />
      {error && <ErrorState message={error} onRetry={reload} />}
      {loading && <Skeleton className="h-96 w-full" />}
      {profile && (
        <div className="grid gap-6 lg:grid-cols-[1fr_300px]">
          <div>
            {warnings.map((w) => <Alert key={w} tone="amber" className="mb-3">{w}</Alert>)}
            <ProfileEditor value={profile} onChange={(p) => { setData(p); setDirty(true); }} />
          </div>
          <div className="space-y-5 lg:sticky lg:top-20 lg:self-start">
            <Card>
              <CardHeader><div><CardTitle>Profile strength</CardTitle><CardDescription>Better profiles get better matches.</CardDescription></div></CardHeader>
              <CardContent>
                <div className="mb-2 flex items-baseline justify-between"><span className="text-2xl font-semibold tabular-nums">{profile.completeness}%</span></div>
                <Progress value={profile.completeness} barClassName={profile.completeness >= 80 ? "bg-emerald-500" : undefined} />
                {profile.missing_fields.length > 0 && (
                  <p className="mt-3 text-[12.5px] text-muted-foreground">Add: {profile.missing_fields.map((f) => FIELD_LABEL[f] ?? f).join(", ")}</p>
                )}
              </CardContent>
            </Card>
            <Card>
              <CardHeader><div><CardTitle>Resume</CardTitle><CardDescription>Re-uploading fills empty fields and adds new skills; it never overwrites your edits.</CardDescription></div></CardHeader>
              <CardContent>
                <ResumeUpload compact currentFile={profile.resume_filename} onParsed={(r) => { setData(r.profile); setWarnings(r.warnings); }} />
              </CardContent>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
