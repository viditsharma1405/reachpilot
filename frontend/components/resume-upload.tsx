"use client";

import { FileText, Loader2, UploadCloud } from "lucide-react";
import { useRef, useState, type DragEvent } from "react";
import { toast } from "sonner";

import { Alert } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { ResumeParseResult } from "@/types";

const MAX_MB = 5;

export function ResumeUpload({ onParsed, compact, currentFile }: { onParsed: (r: ResumeParseResult) => void; compact?: boolean; currentFile?: string | null }) {
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [drag, setDrag] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handle(file: File | undefined) {
    if (!file) return;
    setError(null);
    if (!file.name.toLowerCase().endsWith(".pdf")) return setError("Please upload a PDF file.");
    if (file.size > MAX_MB * 1024 * 1024) return setError(`File is larger than ${MAX_MB} MB.`);
    const form = new FormData();
    form.append("file", file);
    setBusy(true);
    try {
      const r = await api<ResumeParseResult>("/api/profile/resume", { method: "POST", form });
      toast.success(`Extracted your profile (${r.extraction_method === "heuristic" ? "rule-based" : "local AI + fact check"})`);
      onParsed(r);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Upload failed.");
    } finally {
      setBusy(false);
      if (input.current) input.current.value = "";
    }
  }

  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setDrag(false);
    handle(e.dataTransfer.files?.[0]);
  };

  return (
    <div>
      <button type="button" disabled={busy} onClick={() => input.current?.click()}
        onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)} onDrop={onDrop}
        className={cn("flex w-full flex-col items-center justify-center rounded-lg border-2 border-dashed bg-white text-center transition-colors",
          compact ? "px-4 py-5" : "px-6 py-12", drag ? "border-primary bg-indigo-50/50" : "border-slate-200 hover:border-indigo-300 hover:bg-slate-50/60")}>
        {busy ? (
          <>
            <Loader2 className="size-7 animate-spin text-primary" />
            <div className="mt-3 text-sm font-medium">Reading your resume…</div>
            <div className="mt-1 text-[12.5px] text-muted-foreground">Extracting text, structuring it and checking every item against the PDF. This can take ~30s with the local model.</div>
          </>
        ) : (
          <>
            <div className="flex size-11 items-center justify-center rounded-full bg-indigo-50 text-indigo-600"><UploadCloud className="size-5" /></div>
            <div className="mt-3 text-sm font-medium">{currentFile ? "Upload a new resume" : "Drop your resume here, or click to browse"}</div>
            <div className="mt-1 text-[12.5px] text-muted-foreground">PDF with selectable text · max {MAX_MB} MB</div>
            {currentFile && <div className="mt-2 inline-flex items-center gap-1 text-[12px] text-muted-foreground"><FileText className="size-3.5" />Current: {currentFile}</div>}
          </>
        )}
      </button>
      <input ref={input} type="file" accept="application/pdf,.pdf" className="hidden" onChange={(e) => handle(e.target.files?.[0])} />
      {!compact && (
        <p className="mt-2 text-center text-[12px] text-muted-foreground">
          Just exploring?{" "}
          <button type="button" disabled={busy} className="font-medium text-primary hover:underline"
            onClick={async () => {
              const blob = await fetch("/sample-resume.pdf").then((r) => r.blob());
              handle(new File([blob], "sample-resume.pdf", { type: "application/pdf" }));
            }}>
            Try it with a sample resume
          </button>{" "}
          (a fictional candidate).
        </p>
      )}
      {error && <Alert tone="red" className="mt-3">{error}</Alert>}
    </div>
  );
}
