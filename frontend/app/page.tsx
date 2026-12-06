import { ArrowRight, BadgeCheck, FileText, Gauge, Lock, MailCheck, PenLine, Search, ShieldCheck, Sparkles } from "lucide-react";
import Link from "next/link";

import { Logo } from "@/components/logo";
import { Button } from "@/components/ui";

const STEPS = [
  { icon: FileText, title: "Add your background", body: "Upload a PDF resume or fill it in by hand. We pull out education, experience, projects and skills — and you edit anything we got wrong." },
  { icon: Search, title: "Find the right founders", body: "A curated database of Indian startups, ranked by a transparent score: skills, industry interest, target role and experience." },
  { icon: PenLine, title: "Write emails that are true", body: "Every draft is built from a fact sheet of you and the founder. A validator rejects anything it can't trace back to a fact." },
  { icon: MailCheck, title: "Review, approve, track", body: "Nothing goes out without your approval. Track drafts, sends, replies and follow-ups in one place." },
];

const PRINCIPLES = [
  { icon: BadgeCheck, title: "Sourced, not scraped", body: "Every startup and founder links back to public sources, with a verification label and a date." },
  { icon: Gauge, title: "Explainable matching", body: "No black-box scores. See exactly how each match was computed and why a founder is relevant." },
  { icon: ShieldCheck, title: "No invented facts", body: "Shared schools, past employers, projects — only if they're real. Otherwise we say so honestly." },
  { icon: Lock, title: "Frugal & resilient", body: "Free-tier AI (Gemini, with Groq and local Ollama as fallbacks) plus a deterministic fact-only fallback. Works even with no AI at all." },
];

export default function Landing() {
  return (
    <div className="min-h-screen bg-white">
      <header className="mx-auto flex h-16 max-w-6xl items-center justify-between px-6">
        <Logo />
        <div className="flex items-center gap-2">
          <Button variant="ghost" asChild><Link href="/login">Log in</Link></Button>
          <Button asChild><Link href="/register">Get started</Link></Button>
        </div>
      </header>

      <section className="relative overflow-hidden">
        <div className="pointer-events-none absolute inset-x-0 top-0 h-[480px] bg-[radial-gradient(60%_60%_at_50%_0%,rgba(99,102,241,0.12),transparent)]" />
        <div className="relative mx-auto grid max-w-6xl items-center gap-12 px-6 pb-28 pt-14 lg:grid-cols-[1.05fr_1fr]">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 text-[12px] font-medium text-indigo-700">
              <Sparkles className="size-3.5" />Networking copilot for India&apos;s startup ecosystem
            </span>
            <h1 className="mt-5 text-[40px] font-semibold leading-[1.1] tracking-tight text-slate-900 sm:text-[48px]">
              Find the right founders.<br />Build meaningful connections.
            </h1>
            <p className="mt-5 max-w-xl text-[17px] leading-relaxed text-slate-600">
              ReachPilot matches your background against a hand-researched database of Indian startups, explains why each founder is relevant,
              and drafts a short, honest cold email you can edit, approve and track.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Button size="lg" asChild><Link href="/register">Start with your resume <ArrowRight /></Link></Button>
              <Button size="lg" variant="secondary" asChild><Link href="/login">I have an account</Link></Button>
            </div>
            <p className="mt-4 text-[12.5px] text-slate-500">Test mode: emails are delivered only to your own inbox — never to founders.</p>
          </div>

          {/* Product preview (illustrative, not real people) */}
          <div className="relative">
            <div className="rounded-xl border bg-white p-4 shadow-pop">
              <div className="mb-3 flex items-center justify-between">
                <div className="text-[13px] font-semibold">Recommended founders</div>
                <div className="text-[11px] text-slate-500">Ranked by match score</div>
              </div>
              {[
                { n: "Founder A", c: "AI infrastructure · Bengaluru", s: 92, r: "Overlap on Python, LLMs, Kubernetes" },
                { n: "Founder B", c: "Developer tools · Bengaluru", s: 84, r: "You both studied at the same IIT" },
                { n: "Founder C", c: "Fintech · Mumbai", s: 61, r: "Your payments project matches their focus" },
              ].map((x, i) => (
                <div key={x.n} className={`flex items-center gap-3 rounded-lg px-3 py-3 ${i === 0 ? "bg-indigo-50/60" : ""}`}>
                  <div className="flex size-9 items-center justify-center rounded-full bg-slate-100 text-[12px] font-semibold text-slate-600">{x.n.split(" ")[1]}</div>
                  <div className="min-w-0 flex-1">
                    <div className="text-[13.5px] font-medium">{x.n}</div>
                    <div className="truncate text-[12px] text-slate-500">{x.c}</div>
                    <div className="mt-0.5 truncate text-[12px] text-emerald-700">✓ {x.r}</div>
                  </div>
                  <div className={`text-[15px] font-semibold tabular-nums ${x.s > 80 ? "text-emerald-600" : "text-indigo-600"}`}>{x.s}</div>
                </div>
              ))}
            </div>
            <div className="absolute -bottom-20 -left-6 hidden w-72 rounded-xl border bg-white p-4 text-[12.5px] shadow-pop sm:block">
              <div className="font-medium">Draft · 104 words</div>
              <p className="mt-1.5 leading-relaxed text-slate-600">Hi —, I noticed we&apos;re both from the same college. A recent project of mine…</p>
              <div className="mt-2 flex gap-1.5"><span className="rounded bg-emerald-50 px-1.5 py-0.5 text-emerald-700">Fact-checked</span><span className="rounded bg-slate-100 px-1.5 py-0.5 text-slate-600">Needs approval</span></div>
            </div>
          </div>
        </div>
      </section>

      <section className="border-t bg-slate-50/70 py-20">
        <div className="mx-auto max-w-6xl px-6">
          <h2 className="text-2xl font-semibold tracking-tight">How it works</h2>
          <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {STEPS.map((s, i) => (
              <div key={s.title} className="rounded-lg border bg-white p-5 shadow-card">
                <div className="flex items-center gap-2 text-[12px] font-medium text-indigo-600"><s.icon className="size-4" />Step {i + 1}</div>
                <div className="mt-3 text-[15px] font-semibold">{s.title}</div>
                <p className="mt-1.5 text-[13.5px] leading-relaxed text-slate-600">{s.body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="py-20">
        <div className="mx-auto max-w-6xl px-6">
          <h2 className="text-2xl font-semibold tracking-tight">Built on honest data</h2>
          <p className="mt-2 max-w-2xl text-slate-600">Cold outreach only works when it&apos;s credible. These are the rules ReachPilot is built around.</p>
          <div className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {PRINCIPLES.map((p) => (
              <div key={p.title}>
                <div className="flex size-9 items-center justify-center rounded-md bg-indigo-50 text-indigo-600"><p.icon className="size-4" /></div>
                <div className="mt-3 font-semibold">{p.title}</div>
                <p className="mt-1 text-[13.5px] leading-relaxed text-slate-600">{p.body}</p>
              </div>
            ))}
          </div>
          <div className="mt-14 flex flex-col items-start justify-between gap-4 rounded-xl bg-sidebar px-8 py-8 text-white sm:flex-row sm:items-center">
            <div>
              <div className="text-xl font-semibold">Your next opportunity is one good email away.</div>
              <div className="mt-1 text-[14px] text-slate-300">Set up your profile in under two minutes.</div>
            </div>
            <Button size="lg" asChild className="bg-white text-slate-900 hover:bg-slate-100"><Link href="/register">Get started <ArrowRight /></Link></Button>
          </div>
        </div>
      </section>
      <footer className="border-t py-6 text-center text-[12px] text-slate-500">ReachPilot · built for the Proofr founding-engineer assignment · test mode only</footer>
    </div>
  );
}
