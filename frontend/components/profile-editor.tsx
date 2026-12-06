"use client";

import { Briefcase, FolderGit2, GraduationCap, Heart, Plus, Target, Trash2, UserRound } from "lucide-react";
import type { ReactNode } from "react";

import { TagInput } from "@/components/common";
import { Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Label, Textarea } from "@/components/ui";
import type { Education, Experience, Profile, Project } from "@/types";

export const SKILL_SUGGESTIONS = ["Python", "TypeScript", "React", "Node.js", "Go", "Java", "PostgreSQL", "Docker", "Kubernetes", "AWS",
  "Machine Learning", "LLMs", "RAG", "AI Agents", "FastAPI", "Next.js", "Data Analysis", "Product Management", "UI/UX Design"];
export const ROLE_SUGGESTIONS = ["Software Engineer", "Backend Engineer", "Frontend Engineer", "AI/ML Engineer", "Data Scientist",
  "Data Engineer", "DevOps / Platform Engineer", "Mobile Engineer", "Product Manager", "Product Designer", "Founder's Office / Generalist", "Growth / Marketing"];
export const INDUSTRY_SUGGESTIONS = ["AI / ML", "Developer Tools", "SaaS", "Fintech", "HealthTech", "EdTech", "Consumer Tech", "Deep Tech", "Data & Analytics", "Climate & Energy"];
export const CITY_SUGGESTIONS = ["Bengaluru", "Mumbai", "Delhi NCR", "Hyderabad", "Chennai", "Pune", "Remote"];

function Section({ icon, title, description, children, action }: { icon: ReactNode; title: string; description?: string; children: ReactNode; action?: ReactNode }) {
  return (
    <Card>
      <CardHeader>
        <div className="flex gap-3">
          <div className="mt-0.5 flex size-8 items-center justify-center rounded-md bg-slate-100 text-slate-600 [&_svg]:size-4">{icon}</div>
          <div><CardTitle>{title}</CardTitle>{description && <CardDescription>{description}</CardDescription>}</div>
        </div>
        {action}
      </CardHeader>
      <CardContent className="space-y-4">{children}</CardContent>
    </Card>
  );
}

function ListItem({ children, onRemove }: { children: ReactNode; onRemove: () => void }) {
  return (
    <div className="relative rounded-md border bg-slate-50/50 p-4 pr-12">
      {children}
      <button type="button" onClick={onRemove} className="absolute right-3 top-3 rounded p-1.5 text-muted-foreground hover:bg-red-50 hover:text-red-600" aria-label="Remove">
        <Trash2 className="size-4" />
      </button>
    </div>
  );
}

export function ProfileEditor({ value, onChange }: { value: Profile; onChange: (p: Profile) => void }) {
  const set = <K extends keyof Profile>(k: K, v: Profile[K]) => onChange({ ...value, [k]: v });
  const updateAt = <T,>(list: T[], i: number, patch: Partial<T>) => list.map((x, j) => (j === i ? { ...x, ...patch } : x));

  return (
    <div className="space-y-5">
      <Section icon={<UserRound />} title="Basics">
        <div className="grid gap-4 sm:grid-cols-2">
          <div><Label>Full name *</Label><Input value={value.name} onChange={(e) => set("name", e.target.value)} /></div>
          <div><Label>Headline</Label><Input placeholder="e.g. Final-year CS student building AI agents" value={value.headline} onChange={(e) => set("headline", e.target.value)} /></div>
          <div><Label>Current city</Label><Input value={value.location} onChange={(e) => set("location", e.target.value)} /></div>
          <div><Label>LinkedIn URL</Label><Input placeholder="https://linkedin.com/in/…" value={value.linkedin_url} onChange={(e) => set("linkedin_url", e.target.value)} /></div>
          <div><Label>GitHub / portfolio URL</Label><Input placeholder="https://github.com/…" value={value.github_url} onChange={(e) => set("github_url", e.target.value)} /></div>
        </div>
      </Section>

      <Section icon={<Target />} title="What you're looking for" description="Drives the role and industry parts of the match score.">
        <div><Label>Target roles</Label><TagInput value={value.target_roles} onChange={(v) => set("target_roles", v)} placeholder="Type a role and press Enter" suggestions={ROLE_SUGGESTIONS} /></div>
        <div><Label>Preferred industries</Label><TagInput value={value.preferred_industries} onChange={(v) => set("preferred_industries", v)} placeholder="e.g. AI / ML" suggestions={INDUSTRY_SUGGESTIONS} /></div>
        <div className="grid gap-4 sm:grid-cols-2">
          <div><Label>Preferred cities</Label><TagInput value={value.preferred_locations} onChange={(v) => set("preferred_locations", v)} placeholder="e.g. Bengaluru" suggestions={CITY_SUGGESTIONS} /></div>
          <div><Label>Interests</Label><TagInput value={value.interests} onChange={(v) => set("interests", v)} placeholder="e.g. developer tools" /></div>
        </div>
        <div><Label>Outreach goal</Label><Input placeholder="e.g. find a summer 2027 backend internship" value={value.outreach_goal} onChange={(e) => set("outreach_goal", e.target.value)} /></div>
      </Section>

      <Section icon={<Heart />} title="A bit about you (optional)"
        description="Founders reply to people they have something in common with. We only use these to find genuine connections.">
        <div className="grid gap-4 sm:grid-cols-2">
          <div><Label>Where did you grow up?</Label><Input placeholder="e.g. Patna" value={value.hometown} onChange={(e) => set("hometown", e.target.value)} /></div>
          <div><Label>What do you spend real time on outside work or study?</Label>
            <TagInput value={value.activities} onChange={(v) => set("activities", v)} placeholder="e.g. Physics Olympiad, robotics club"
              suggestions={["Physics Olympiad", "Math Olympiad", "Student satellite team", "Hyperloop team", "Robotics club", "Open source", "Hackathons", "Competitive programming", "Debate", "NSS / volunteering"]} /></div>
        </div>
      </Section>

      <Section icon={<Target />} title="Skills" description="Only list skills you can talk about in an interview — they appear in your emails.">
        <TagInput value={value.skills} onChange={(v) => set("skills", v)} placeholder="Add a skill and press Enter" suggestions={SKILL_SUGGESTIONS} />
      </Section>

      <Section icon={<GraduationCap />} title="Education"
        action={<Button size="sm" variant="secondary" onClick={() => set("education", [...value.education, { institution: "", degree: "", field: "", start_year: "", end_year: "" } as Education])}><Plus />Add</Button>}>
        {value.education.length === 0 && <p className="text-[13px] text-muted-foreground">No education added yet.</p>}
        {value.education.map((e, i) => (
          <ListItem key={i} onRemove={() => set("education", value.education.filter((_, j) => j !== i))}>
            <div className="grid gap-3 sm:grid-cols-6">
              <div className="sm:col-span-3"><Label>Institution</Label><Input value={e.institution} onChange={(ev) => set("education", updateAt(value.education, i, { institution: ev.target.value }))} /></div>
              <div className="sm:col-span-3"><Label>Degree</Label><Input value={e.degree} onChange={(ev) => set("education", updateAt(value.education, i, { degree: ev.target.value }))} /></div>
              <div className="sm:col-span-2"><Label>Field</Label><Input value={e.field} onChange={(ev) => set("education", updateAt(value.education, i, { field: ev.target.value }))} /></div>
              <div className="sm:col-span-2"><Label>Start</Label><Input value={e.start_year} onChange={(ev) => set("education", updateAt(value.education, i, { start_year: ev.target.value }))} /></div>
              <div className="sm:col-span-2"><Label>End</Label><Input value={e.end_year} onChange={(ev) => set("education", updateAt(value.education, i, { end_year: ev.target.value }))} /></div>
            </div>
          </ListItem>
        ))}
      </Section>

      <Section icon={<Briefcase />} title="Experience"
        action={<Button size="sm" variant="secondary" onClick={() => set("experience", [...value.experience, { company: "", title: "", start: "", end: "", description: "" } as Experience])}><Plus />Add</Button>}>
        {value.experience.length === 0 && <p className="text-[13px] text-muted-foreground">No experience yet — internships, freelance and open-source roles count.</p>}
        {value.experience.map((e, i) => (
          <ListItem key={i} onRemove={() => set("experience", value.experience.filter((_, j) => j !== i))}>
            <div className="grid gap-3 sm:grid-cols-6">
              <div className="sm:col-span-3"><Label>Company</Label><Input value={e.company} onChange={(ev) => set("experience", updateAt(value.experience, i, { company: ev.target.value }))} /></div>
              <div className="sm:col-span-3"><Label>Title</Label><Input value={e.title} onChange={(ev) => set("experience", updateAt(value.experience, i, { title: ev.target.value }))} /></div>
              <div className="sm:col-span-3"><Label>Start</Label><Input value={e.start} onChange={(ev) => set("experience", updateAt(value.experience, i, { start: ev.target.value }))} /></div>
              <div className="sm:col-span-3"><Label>End</Label><Input placeholder="Present" value={e.end} onChange={(ev) => set("experience", updateAt(value.experience, i, { end: ev.target.value }))} /></div>
              <div className="sm:col-span-6"><Label>What you did</Label><Textarea rows={3} value={e.description} onChange={(ev) => set("experience", updateAt(value.experience, i, { description: ev.target.value }))} /></div>
            </div>
          </ListItem>
        ))}
      </Section>

      <Section icon={<FolderGit2 />} title="Projects" description="Your strongest proof of work — the best-matching project is used in each email."
        action={<Button size="sm" variant="secondary" onClick={() => set("projects", [...value.projects, { name: "", description: "", technologies: [] } as Project])}><Plus />Add</Button>}>
        {value.projects.length === 0 && <p className="text-[13px] text-muted-foreground">No projects yet.</p>}
        {value.projects.map((p, i) => (
          <ListItem key={i} onRemove={() => set("projects", value.projects.filter((_, j) => j !== i))}>
            <div className="grid gap-3">
              <div><Label>Project name</Label><Input value={p.name} onChange={(ev) => set("projects", updateAt(value.projects, i, { name: ev.target.value }))} /></div>
              <div><Label>Description</Label><Textarea rows={2} value={p.description} onChange={(ev) => set("projects", updateAt(value.projects, i, { description: ev.target.value }))} /></div>
              <div><Label>Technologies</Label><TagInput value={p.technologies} onChange={(v) => set("projects", updateAt(value.projects, i, { technologies: v }))} placeholder="e.g. Python" /></div>
            </div>
          </ListItem>
        ))}
      </Section>
    </div>
  );
}

/** Strip read-only fields before PUT /api/profile and drop empty list rows. */
export function toUpdatePayload(p: Profile) {
  const { resume_filename, extraction_method, updated_at, completeness, missing_fields, ...rest } = p;
  void resume_filename; void extraction_method; void updated_at; void completeness; void missing_fields;
  return {
    ...rest,
    education: rest.education.filter((e) => e.institution.trim()),
    experience: rest.experience.filter((e) => e.company.trim()),
    projects: rest.projects.filter((x) => x.name.trim()),
  };
}
