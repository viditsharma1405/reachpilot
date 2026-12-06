export interface User {
  id: number;
  email: string;
  full_name: string;
  created_at: string;
}

export interface Education {
  institution: string;
  degree: string;
  field: string;
  start_year: string;
  end_year: string;
}
export interface Experience {
  company: string;
  title: string;
  start: string;
  end: string;
  description: string;
}
export interface Project {
  name: string;
  description: string;
  technologies: string[];
}

export interface Profile {
  name: string;
  headline: string;
  location: string;
  linkedin_url: string;
  github_url: string;
  outreach_goal: string;
  hometown: string;
  activities: string[];
  education: Education[];
  experience: Experience[];
  skills: string[];
  projects: Project[];
  interests: string[];
  target_roles: string[];
  preferred_industries: string[];
  preferred_locations: string[];
  resume_filename?: string | null;
  extraction_method?: string | null;
  updated_at?: string | null;
  completeness: number;
  missing_fields: string[];
}

export interface ResumeParseResult {
  profile: Profile;
  extraction_method: string;
  warnings: string[];
  characters_extracted: number;
  replaced_sections: string[];
  kept_sections: string[];
  previous_profile: Profile | null;
}

export interface StartupBrief {
  id: number;
  name: string;
  website: string;
  domain: string;
  industry: string;
  headquarters: string;
  funding_stage: string | null;
  description: string;
  tags: string[];
  technologies: string[];
}

export interface Startup extends StartupBrief {
  slug: string;
  founded_year: number | null;
  source_urls: string[];
  why_selected: string;
  verification_status: string;
  last_verified: string | null;
  mx_status: string | null;
  mx_records: string[];
  mx_checked_at: string | null;
  founders: { id: number; full_name: string; designation: string; linkedin_url: string | null; verification_status: string; email_status: string }[];
}

export interface Founder {
  id: number;
  full_name: string;
  designation: string;
  linkedin_url: string | null;
  background: string;
  education: string[];
  previous_companies: string[];
  expertise: string[];
  hometown: string | null;
  activities: string[];
  public_email: string | null;
  email_status: string;
  email_source_url: string | null;
  source_urls: string[];
  verification_status: string;
  last_verified: string | null;
  startup: StartupBrief;
}

export interface MatchComponents {
  skill: number;
  industry: number;
  role: number;
  experience: number;
  commonality_bonus: number;
  contact_fit?: number;
}

export interface Match {
  founder: Founder;
  score: number;
  components: MatchComponents;
  reasons: string[];
  commonalities: string[];
  matched_skills: string[];
  semantic_method: string;
  computed_at: string | null;
  outreach_id: number | null;
  outreach_status: OutreachStatus | null;
}

export interface Recommendations {
  total: number;
  semantic_method: string;
  weights: Record<string, number>;
  results: Match[];
  stale: boolean;
  computed_at: string | null;
}

export interface FounderDetail {
  weights: Record<string, number>;
  founder: Founder;
  startup: Startup;
  cofounders: { id: number; full_name: string; designation: string }[];
  match: Match | null;
  outreach: { id: number; status: OutreachStatus } | null;
}

export interface EmailDiscovery {
  founder_id: number;
  domain: string;
  public_email: string | null;
  email_status: string;
  mx_status: string;
  mx_records: string[];
  candidates: { address: string; pattern: string; prior_confidence: number; basis: string }[];
  mail_provider: string | null;
  pattern_evidence: { pattern: string; share: number | null; agreement: string; detail: string; sources: string[] } | null;
  smtp_verification: string;
  note: string;
}

export type OutreachStatus = "draft" | "approved" | "sent_test" | "replied" | "follow_up" | "rejected";

export interface OutreachEvent {
  id: number;
  event_type: string;
  from_status: string | null;
  to_status: string | null;
  detail: string;
  created_at: string;
}

export interface Outreach {
  id: number;
  founder_id: number;
  startup_id: number;
  founder_name: string;
  founder_designation: string;
  startup_name: string;
  startup_industry: string;
  subject: string;
  body: string;
  word_count: number;
  personalization: string[];
  facts_used: string[];
  generation_method: string;
  generation_warnings: string[];
  status: OutreachStatus;
  notes: string;
  match_score: number | null;
  created_at: string;
  updated_at: string | null;
  approved_at: string | null;
  sent_at: string | null;
  sent_to: string | null;
  send_attempts: number;
  error_detail: string | null;
  events: OutreachEvent[];
}

export interface DashboardStats {
  total_startups: number;
  total_founders: number;
  verified_founders: number;
  recommended_founders: number;
  strong_matches: number;
  emails_generated: number;
  drafts: number;
  approved: number;
  sent_test: number;
  replied: number;
  follow_ups: number;
  rejected: number;
  profile_completeness: number;
  industry_breakdown: { industry: string; count: number }[];
  status_breakdown: { status: string; count: number }[];
  top_matches: { founder_id: number; name: string; company: string; designation: string; score: number }[];
  recent_activity: { id: number; type: string; to_status: string | null; detail: string; founder: string; outreach_id: number; at: string }[];
}

export interface SystemStatus {
  test_mode: boolean;
  email_backend: string;
  test_recipient_configured: boolean;
  test_recipient_masked: string | null;
  llm_available: boolean;
  llm_model: string;
  llm_chain: string[];
  embeddings: string;
  database: string;
}
