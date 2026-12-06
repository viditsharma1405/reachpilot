# ReachPilot — Methodology

*An AI-assisted cold-outreach tool for reaching founders of Indian startups. Built for the Proofr Founding Full-Stack Tech Internship assignment.*

> **Before submitting:** read this end to end and edit it into your own words. Fill in the hosted link, the repo URL and hours spent. Delete any claim you can't explain in the walkthrough.

---

## 1. Approach

**The problem as I understood it.** Mapped helps finance professionals reach the right people: it reads their background, finds relevant contacts, ranks them by what they have in common, and drafts a personal email. The brief asks for the same loop for **startups in India**, with **our own sourced database** and **no paid AI**. Behind that sit three user problems:

1. **Who should I write to?** Students and early-career engineers don't know which founders are relevant to them, or why.
2. **How do I reach them?** Founder emails are rarely public, and guessed addresses bounce or land in spam.
3. **What do I say?** Generic "I am passionate about your company" emails get ignored. Personal ones take 20 minutes each, and AI-written ones tend to make things up (a mutual friend that doesn't exist, a metric you never achieved).

**What I built.** ReachPilot is a working web app covering the whole loop:

| Mapped step | ReachPilot |
|---|---|
| Add your background | PDF resume upload → structured profile (education, experience, projects, skills, interests). Every field is editable. Manual entry also works. |
| Find the right people | A ranked list of **74 founders across 33 Indian startups**. Each has a 0–100 score with a component breakdown and plain-English reasons. Filters cover industry, city, stage, target role and minimum score. |
| Profile view | A founder page with background, education, past companies, company details, cited sources, verification labels and a live email-discovery panel. |
| Review and send | A draft built from a fact sheet. The user can edit, regenerate (warm/direct/formal), copy, approve, preview and **send a test to their own inbox only**. |
| Track outreach | Status workflow (draft → approved → sent (test) → replied / follow-up / rejected), a full event timeline per email, and a dashboard computed live from the database. |

**From a minimal brief to a product.** The decisions that shaped it:

- **The data has to be trustworthy.** A cold-email tool that invents facts is worse than none. So the database cites a source URL for every record, marks *partially verified* data, and stores **zero guessed emails**. The email generator can only use facts it is handed.
- **AI where it adds value, determinism where it matters.** Ranking is a transparent formula, not an LLM opinion. The LLM handles two jobs: structuring messy resumes, and writing natural prose from facts. Both have deterministic fallbacks, so the app is fully usable with no model running.
- **Frugal by default, and AI is optional.** Everything runs on free tiers. Writing and extraction use a provider chain: **Google Gemini (free tier) first, Groq (free tier, open-weight `gpt-oss-120b`) as fallback, local Ollama last**. Keys live only in server environment variables. The app needs **no keys to run**: with none set, deterministic parsing, templates and TF-IDF take over, which keeps the brief's "no API keys needed" true for anyone running the repo.
- **Safe by construction.** The send endpoint never reads a founder's address. The server holds a single `TEST_RECIPIENT`, and it refuses to send if that address is on any startup's domain.

**User journey.** Sign up → upload a CV (or try the bundled sample) → review the extracted profile and pick target roles, industries and cities → see ranked founders → open a profile and see *why* they match → generate an email → edit and approve → preview and send a test to yourself → record replies and follow-ups → the dashboard tracks the funnel.

---

## 2. Data sourcing

**What's in the database (verified 5 December 2026):**

- **33 Indian startups, 74 founders, 227 source citations.**
- **Industries:** AI/ML 6, Developer Tools 6, Fintech 6, SaaS 5, HealthTech 4, EdTech 2, Deep Tech 2, Consumer Tech 2.
- **Cities:** Bengaluru 23, Mumbai 5, Chennai 2, Hyderabad 2, Noida 1. Several companies also have a US office; both are listed where true.
- **Founder verification:** 54 *verified*, 20 *partially verified*. Partial means sources disagreed, or a detail came from only one source.
- **Files:** `data/startups.json` (canonical), `data/startups.csv`, `data/founders.csv`, and the raw research batches in `data/research/`.

**How I chose the startups — "companies I'd want to work at".** The target user is a software or AI engineer early in their career, so I picked product companies where an engineer gets ownership and hard technical problems:

- **AI/ML:** Sarvam AI, Composio, TrueFoundry, Simplismart, Gnani.ai, Neysa. Indian-language LLMs, agent infrastructure, inference and GPU cloud.
- **Developer tools:** Postman, Hasura, BrowserStack, SigNoz, Appsmith, Keploy. Open source, APIs and observability.
- **Fintech:** Razorpay, Juspay, Zerodha, CRED, smallcase, Plum. Payment rails and investing infrastructure.
- **SaaS:** Chargebee, Darwinbox, Whatfix, Rocketlane, CleverTap. Indian companies selling globally.
- **HealthTech, EdTech, Deep Tech, Consumer:** Qure.ai, NIRAMAI, Eka Care, Ultrahuman, Scaler, PhysicsWallah, Pixxel, Skyroot Aerospace, Zepto, Rapido.

The mix is deliberate. It spans seed to late stage, so the matcher has meaningful contrast to work with. Each record has a `why_selected` line explaining the pick.

**What I left out, and why.**

- Companies now headquartered abroad with mostly non-Indian teams (Atlan → Singapore; Smallest.ai → San Francisco).
- Companies acquired and absorbed (Portkey → Palo Alto Networks, 2026; Setu → Pine Labs subsidiary).
- Companies with founder details I couldn't corroborate from a reputable source.
- Already-public companies (Zomato, Swiggy, Freshworks). They aren't the startups this user is trying to reach.

**How founder details were collected.** For each company I ran targeted web searches and read the results. Sources were company "About" and leadership pages, Y Combinator company pages, press interviews (YourStory, Inc42, TechCrunch, Entrepreneur India, Business Today, Business Standard), university alumni pages (IIT Madras, IIIT Hyderabad, BITS Pilani) and Wikipedia. For each founder I recorded only:

- name and designation
- a 1–2 sentence factual background
- education and previous companies, as lists (these drive the "you both studied at…" commonalities)
- expertise tags
- source URLs, a verification status and the verification date

**Data-quality rules I followed:**

1. **No fabrication.** If I couldn't find a founder's education, the field is empty and the UI says *"Not publicly available."* LinkedIn URLs aren't stored unless verified, and none were in this pass.
2. **Conflicts are surfaced, not resolved by guessing.** Example: sources disagree on whether Rapido co-founder Aravind Sanka studied at IIT Bhubaneswar or IIT Kharagpur. His education is left empty and the record is marked *partially verified*.
3. **Stale facts were caught.** Whatfix co-founder Khadim Batti died in September 2026, and Vara Kumar Namburu became CEO. Older directory pages still list Batti as CEO. The database reflects the company's own press release.
4. **Respecting site terms.** Nothing was bulk-scraped. Research was search plus reading public pages. LinkedIn was not scraped. Live DNS lookups were the only automated network access.
5. **Indicative fields are labelled.** Funding stage and "publicly associated technology" are best-effort signals from public sources (open-source repos, engineering blogs, press). They feed the matching but aren't presented as audited facts.

**Reproducibility.** `python3 data/build_dataset.py` validates every record (required fields, source URLs on every founder, no duplicate slugs) and regenerates the JSON and CSVs. `uv run python -m seed.seed --check-mx` upserts into Postgres and runs live MX lookups.

---

## 3. Email-finding method

**Principle:** we never present a guessed address as a fact. The database has an `email_status` per founder (`not_found` / `public_listed` / `pattern_unverified` / `verified`). In this sample, all 74 founders are `not_found`. That's honest: founders rarely publish personal emails, and guessing to make the dataset look complete would defeat the purpose.

### What is implemented and running (on the real sample)

1. **Domain resolution.** Each startup's mail domain is taken from its own website (for example, Juspay's site is `juspay.io` but its mail domain is `juspay.in`).
2. **Live DNS MX check.** This confirms the domain accepts email and identifies the provider. **Result on our 33 domains: all 33 have valid MX records; 28 use Google Workspace and 5 use Microsoft 365** (one behind a FortiMail gateway). The founder page runs this live, ignoring Google's `mx-verification` pseudo-records.
3. **Pattern generation.** Candidates come from the eight most common corporate formats: `first@`, `first.last@`, `flast@`, `firstlast@`, `firstl@`, `f.last@`, `last@`, `first_last@`. Names are ASCII-normalised. Each pattern carries a **heuristic prior** (e.g. `first@` ranks highest, since small startups usually give founders their first name). This is a ranking aid, labelled in the UI as *"Unverified pattern guesses"*, not a probability.
4. **Safety.** None of these addresses can be used for sending. The send path only knows `TEST_RECIPIENT`.

### What I would add in production (proposed, not built)

5. **Harvest publicly listed addresses first.** The highest-precision, zero-cost source. Candidates: the company website (contact, press and investor pages), the founder's personal site or blog, conference speaker pages, press releases, podcast show notes, and DNS/`security.txt`/WHOIS contacts. Use a polite crawler that respects `robots.txt`, limited to the company's own domain and the founder's own pages. Store the source URL with the address (`email_status = public_listed`).
6. **Learn the company's pattern from any one known address.** If the company publishes `careers@` plus one named employee address (e.g. `priya@company.com`), the format is known. Applying it to the founder raises confidence sharply.
7. **SMTP verification**, run from a dedicated VPS with outbound port 25 open (most cloud and home networks block it). Connect to the MX, `HELO` with a properly configured domain, then `MAIL FROM` and `RCPT TO:<candidate>`, without ever sending `DATA`.
   - `250` → mailbox likely exists. `550 5.1.1` → doesn't exist.
   - **Catch-all detection.** First probe a random address like `zq81x7@domain`. If that's also accepted, the domain is catch-all and every candidate "passes", so the result is meaningless. Mark it `risky`, not `verified`.
   - **Provider quirks** in our sample: Google Workspace generally rejects unknown recipients at RCPT time, so verification is informative for 28/33 domains. Microsoft 365 tenants often accept at RCPT and bounce later (directory-based edge blocking varies), so 5/33 need a fallback signal. Greylisting (`451`) needs a retry after 5–15 minutes.
   - **Rate limits:** ≤1 probe per domain per few seconds, a few hundred per IP per day, stop at the first confirmed hit. Aggressive probing gets the IP blocklisted and is poor etiquette.
8. **Confidence score** = pattern prior × SMTP result × catch-all flag × corroboration (e.g. the same address seen on a public page). Show the user *"verified"*, *"likely"* or *"risky"*, and only allow real sends to *verified* or *public_listed* addresses.
9. **Commercial fallback** for the hard 20–30% (catch-all and M365 domains): a finder or verifier API (Hunter, Snov.io, ZeroBounce, NeverBounce, MillionVerifier) behind a provider interface, called only when the free steps fail.
10. **Feedback loop.** Hard bounces from real sends demote a pattern for that domain. Replies promote it.

### Privacy and legal considerations

- **India's DPDP Act, 2023.** A work email is personal data. Processing should be limited to a clear purpose (one-to-one professional outreach), let people opt out, delete on request, and avoid bulk resale. Founder data in our database is limited to professional facts already published by the founder or the press.
- **Anti-spam norms (and CAN-SPAM/GDPR when founders are abroad).** Only one-to-one, relevant, human-approved emails. No bulk blasting. A clear identity in every email. Honour "please don't contact me". ReachPilot's per-founder duplicate lock (one outreach per founder per user) and mandatory approval step support this.
- **Platform terms.** No LinkedIn scraping (prohibited by its User Agreement), and no logged-in scraping of any site.
- **Deliverability is ethics too.** Sending from the user's own mailbox (Gmail/Outlook OAuth) is more honest than a shared sending domain, and keeps a misbehaving user from harming everyone else.

### Cost per 1,000 founders

Assumptions: we start from 1,000 founders whose company domain is known. About 15% have a publicly listed address. We check about 3 candidates per remaining founder before a hit. About 25% of domains are catch-all or don't answer reliably.

| Step | Self-hosted pipeline | With commercial fallback |
|---|---|---|
| Public-address harvesting (crawler, ~1k domains) | ~$0 (runs on the same VPS) | ~$0 |
| DNS MX lookups (1k) | $0 | $0 |
| SMTP verification (~2,500 probes) | VPS with port 25: ~$5–6/month, handles this volume easily | — |
| Verifier API for catch-all / unclear (~250 founders × ~3 = ~750 checks) | — | ~$3–8 (≈$4–10 per 1,000 checks at entry list prices) |
| Finder API for still-unresolved (~150 founders) | — | ~$5–15 (≈$0.03–0.10 per successful find on entry plans) |
| **Total per 1,000 founders** | **≈ $5–6 (₹450–550)** | **≈ $15–30 (₹1,300–2,600)** |
| Expected yield | ~65–75% verified or public, the rest flagged *risky* | ~80–90% |

*Vendor figures are approximate entry-tier list prices at the time of writing. Check current pricing before buying. Fully outsourcing everything to a finder API costs roughly $30–100 per 1,000. The self-hosted steps above are what make this cheap.* For context, the **human research** behind each verified founder record (finding the founders, reading 2–3 sources) took a few minutes per company with AI-assisted search. At scale that's the real cost, and it's where an LLM-assisted research pipeline (see section 9) pays off.

---

## 4. Matching and personalisation

### Ranking

Every (candidate, founder) pair gets a score from an implemented formula. Nothing is random or hand-assigned:

```
Final = 0.35·Skill + 0.25·Industry + 0.20·Role + 0.20·Experience + CommonalityBonus (≤ 10), capped at 100
```

Each component is on a 0–100 scale:

| Component | How it's computed |
|---|---|
| **Skill (35%)** | 70% **keyword overlap** between the candidate's canonical skills and the startup's skills: its public technologies, focus tags, founder expertise, and skills mentioned in the description (normalised by a cap of 4–8 skills). 30% **semantic similarity**. Skills are canonicalised through a ~90-entry taxonomy (`Postgres` → `PostgreSQL`, `LangGraph`/`multi-agent` → `AI Agents`) so plain overlap works on a small dataset. |
| **Industry (25%)** | Candidate's preferred industries and interests mapped onto a 10-industry taxonomy. Same primary industry → 80–100. Overlap through the startup's tags → 60–80. Otherwise semantic only. Neutral if the candidate gave no preference. |
| **Role (20%)** | Each target role ("AI/ML Engineer", "Backend Engineer"…) maps to a role family with signature skills and typical industries. Score = 60% overlap between the family's skills and what the startup works with + 40% industry fit. The best of the candidate's roles counts. |
| **Experience (20%)** | 60% semantic similarity between the candidate's experience and project text and the startup and founder description + 40% the share of the startup's skills the candidate has *actually used* in a project or job (not just listed). |
| **Bonus (≤10)** | +6 per **genuine shared background**: same institution (IIT/NIT/IIIT/BITS aliases resolved, so "Indian Institute of Technology Madras" = "IIT Madras") or same past employer. +3 if the HQ is in a preferred city. |

**Semantic similarity** uses local embeddings (Ollama `nomic-embed-text`, cached per text) and falls back to TF-IDF cosine (scikit-learn, uni- and bi-grams) when no model is running. Raw cosines from either method are min-max rescaled across the founder pool into [0.1, 0.9]. That makes the two methods comparable, and stops the single most similar founder from automatically scoring 100. The method used is shown in the UI.

**Explanations come from the same computation.** Each component that contributes emits a factual sentence ("Skill overlap with SigNoz's stack: Go, ClickHouse and React", "You both studied at IIT Madras", "Your project 'OpenTrace' used ClickHouse and React, relevant to what SigNoz builds"). The UI shows the full breakdown for every match. Results are stored per user and invalidated whenever the profile changes.

**Sanity check (sample resume: an IIT Madras CS student with agent and observability projects, targeting AI/ML or backend roles in Bengaluru):**

- **Top:** Composio, Hasura (boosted by the shared IIT Madras background), TrueFoundry, SigNoz, Keploy, Appsmith (scores 76–92).
- **Bottom:** consumer hardware and consumer fintech (~15–20).
- **Spread:** median 57.

### Keeping each email true and personal

1. **Fact sheet.** Before writing, the backend assembles a numbered list of the *only* facts allowed. From the candidate: name, education, latest role, the project that best matches *this* startup, skills, interests, and the target role best suited to this startup. From the founder and company: designation, description, focus, public technology and public background. Plus the overlapping skills and any verified commonality.
2. **Constrained generation.** The first available model in the chain (Gemini → Groq → local `llama3.2`) gets that fact sheet with explicit rules: use only these facts, never invent achievements or relationships, imply no connection unless one is listed, 80–130 words, one clear ask, no clichés. The output must be JSON (subject, body) and is validated with Pydantic.
3. **Hallucination check.** Every capitalised term and number in the draft must appear in the fact sheet (with safe aliases such as "IIT Madras"). A list of clichés is rejected ("I hope this email finds you well", "passionate about", "synergy"…). Length and greeting are also checked. A failed draft is retried once with the specific violations as feedback. If it fails again, it is **discarded**.
4. **Deterministic fallback.** A template composer builds the email from the same facts: the shared background if real, why this company (tied to the candidate's own stated interest), the most relevant project, overlapping skills, and the ask. A good, true draft always exists. The UI states which path produced it, lists the personalisation decisions, and shows the full fact sheet.
5. **Honesty when there's nothing in common.** If no shared school or employer exists, the email doesn't pretend. It makes a relevance-based introduction, and the UI says so.

**Measured on 5 Dec 2026** (sample profile, its top 10 founders, each provider on its own):

| Provider · model | Drafts passing the fact check | Median time per email | Resume extraction | Notes |
|---|---|---|---|---|
| Gemini · `gemini-3.5-flash-lite` (primary) | **10 / 10** | 3.6 s | ✅ correct, nothing dropped | Most natural prose |
| Groq · `openai/gpt-oss-120b` (fallback) | **7 / 10** | 2.6 s | ✅ correct | All 3 failures were Groq JSON-mode errors. Free tier is 8,000 tokens/min ≈ 3 emails/min. |
| Ollama · `llama3.2` 3B (local) | **8 / 10** | ~10–25 s | ✅ correct | 2 failed the fact check |

Every failure fell back to the fact-only template, so no user ever got an unchecked draft. In testing, the validator also caught real model errors: a made-up word ("Experthip"), and in an adversarial test, an invented "we met at Davos" plus fake metrics. Both were rejected and replaced by the template. These cases are covered by automated tests.

---

## 5. Tools and AI used

| Tool / model | Used for | Why |
|---|---|---|
| **Claude Code** (Anthropic, agentic coding tool) | Pair-programming: scaffolding, writing and refactoring code, the web research that sourced the database, writing tests, browser-testing the UI, drafting docs | Moving fast on a 2-day deadline while keeping control of decisions. I directed the architecture and product choices, reviewed the code, and verified every data record against its cited sources. |
| **Google Gemini API** (`gemini-3.5-flash-lite`, free tier) | Primary model for resume structuring and email drafting | Much more fluent than a 3B local model, fast, native JSON output (`responseMimeType`), and a free tier with no end date (I avoided `gemini-3.8-flash`, whose free tier ends 31 Dec 2026). |
| **Groq** (`openai/gpt-oss-120b`, free tier) | Automatic fallback when Gemini is rate-limited, down or returns bad JSON | An open-weight model on very fast inference with an OpenAI-compatible JSON mode. A different vendor gives real redundancy. (Groq retired `llama-3.3-70b-versatile` in Aug 2026, so I didn't use it.) |
| **Ollama** + **Llama 3.2 (3B)** | Last-resort local fallback; fully offline development | Open-source, runs on a laptop CPU, no key. |
| **nomic-embed-text** (via Ollama) | Semantic similarity for matching | Open embedding model, ~270 MB, fast on CPU. Replaces Sentence Transformers without pulling in ~1 GB of PyTorch, which doesn't fit free hosting tiers. |
| **scikit-learn** (TF-IDF) | Fallback semantic similarity | Zero-download fallback that works on any host. |
| **PyMuPDF** | PDF text extraction | Fast and robust. Lets us detect scanned or encrypted PDFs and fail clearly. |
| **dnspython** | Live MX lookups | Implements the free first step of email discovery. |
| **Web search** (via Claude Code) | Finding and cross-checking sources for each startup and founder | Each claim has a cited URL. Conflicting claims were downgraded to *partially verified*. |
| **Postgres**, **FastAPI**, **Next.js**, **Tailwind**, **Recharts**, **lucide** | The product itself | See section 6. |

No paid APIs and no telemetry. API keys are optional: they live only in the server's environment, are never sent to the browser or logged (a test checks this), and are never committed.

**Why the chain is safe to swap:** every provider is called through the same `generate_json(prompt, system)` interface and its output goes through the same Pydantic validation and fact check. A different model can change fluency, never the facts. A provider that errors or rate-limits is skipped for 60 seconds.

**Privacy trade-off:** with cloud providers on, resume text and fact sheets leave our server. Google may use free-tier Gemini prompts to improve its products. That's acceptable for a demo with a sample resume. For real users I would use a paid tier with data-use protection, or the local-only mode (`LLM_PROVIDERS=ollama`).

---

## 6. Tech stack and architecture

```
┌──────────────────────── Browser ────────────────────────┐
│  Next.js 14 (App Router, TypeScript, Tailwind)           │
│  Landing · Auth · Onboarding · Discover · Founder ·      │
│  Email editor · Outreach · Dashboard · Database · Settings│
└───────────────▲────────────────── JWT (Bearer) ─────────┘
                │ REST/JSON
┌───────────────┴──────── FastAPI (modular monolith) ──────────────────┐
│ routers: auth · profile · directory · matching · emails · dashboard  │
│ services: resume_parser · matching · email_generator ·               │
│           email_sender (TEST-ONLY) · email_discovery · outreach      │
│ core: config (env) · database · security (bcrypt, JWT)               │
└───┬──────────────────┬──────────────────────┬────────────────┬───────┘
    │ SQLAlchemy       │ HTTP (optional)      │ DNS            │ SMTP / file
┌───▼─────────┐  ┌─────▼───────────────┐  ┌───▼────────┐  ┌────▼──────────────┐
│ PostgreSQL  │  │ LLM chain           │  │ MX lookups │  │ TEST_RECIPIENT    │
│ (Neon/local)│  │ Gemini → Groq →     │  │            │  │ only (Gmail SMTP  │
│ Alembic     │  │ Ollama · fallback:  │  │            │  │ or .eml outbox)   │
└─────────────┘  │ template + TF-IDF   │  └────────────┘  └───────────────────┘
                 └─────────────────────┘
```

**Why this stack.**

- **FastAPI + Pydantic** gives typed request and response validation, the same Pydantic models validate LLM output, and the Python ecosystem covers PDF, ML and DNS work.
- **Next.js + Tailwind** gives a fast, polished UI and deploys to Vercel for free. I built UI primitives in the shadcn/ui style by hand, to avoid a CLI dependency.
- **Postgres** handles relational data with real constraints. JSONB holds list-shaped profile sections that are always read and written as a whole.
- **A modular monolith**: one deployable, clear service boundaries, no microservices.

**Database design** (Alembic migration `286339a767ce`):

- `users`: email unique, bcrypt hash.
- `candidate_profiles`: 1:1 with users. Structured lists in JSONB; resume text kept for re-parsing.
- `startups`: slug unique; industry, HQ and stage indexed; `source_urls`, `verification_status`, `last_verified`, `mx_status`/`mx_records`.
- `founders`: FK to startups; unique `(startup_id, full_name)`; education and previous companies as lists; `public_email` + `email_status` + `email_source_url`; sources and verification.
- `match_results`: unique `(user_id, founder_id)`; score (indexed), components, reasons, commonalities, method.
- `outreach`: unique `(user_id, founder_id)`, which prevents duplicate outreach. Holds subject, body, status, the personalisation and fact sheet used, generation method and warnings, created/approved/sent timestamps, sent_to, attempts and error_detail.
- `outreach_events`: an append-only audit trail of every generate, edit, approve, send, failure and status change.

**API** (all except auth require a Bearer JWT; interactive docs at `/docs`):

```
POST /api/auth/register · POST /api/auth/login · GET /api/auth/me
GET/PUT /api/profile · POST /api/profile/resume
GET /api/startups · /api/startups/facets · /api/startups/{id}
GET /api/founders · /api/founders/{id} · /api/founders/{id}/email-discovery
POST/GET /api/matching/recommendations  (filters: industry, location, stage, role, min_score)
POST /api/emails/generate · GET/PUT /api/emails/{id} · POST /api/emails/{id}/approve · POST /api/emails/{id}/send-test
GET /api/outreach · PUT /api/outreach/{id}/status · DELETE /api/outreach/{id}
GET /api/dashboard/stats · GET /api/system/status · GET /api/health
```

**Data flow:** upload PDF → PyMuPDF text → heuristic parse plus (optionally) LLM parse → grounding filter → apply to the profile (a new resume replaces the resume-derived sections it contains, preferences are kept, and the previous profile is returned for one-click Undo) → matching computes and stores scores → generate builds the fact sheet → LLM draft and validator (or template) → `outreach` row in draft → edit, approve → send-test resolves the server-side `TEST_RECIPIENT`, refuses startup domains, delivers via SMTP or writes an `.eml`, and records the result and events → the dashboard aggregates the tables.

**Quality:** 41 API-level tests (no network; providers mocked) cover the full flow and the brief's edge cases:

- invalid, empty, corrupted, scanned and non-PDF uploads
- an empty profile
- unauthorized access
- duplicate outreach
- model down, model hallucinating, malformed model JSON
- SMTP failure
- a missing or unsafe test recipient
- database down → 503
- cross-user access

The frontend type-checks, lints and builds cleanly. I also ran the whole flow in a browser.

---

## 7. Costs

**Running it today:** **$0/month.**

| Item | Choice | Cost |
|---|---|---|
| Frontend | Vercel Hobby | $0 |
| Backend | Render free web service (512 MB; sleeps when idle, ~30–50s cold start) | $0 |
| Database | Neon free Postgres (0.5 GB; our data is <5 MB) | $0 |
| LLM | Gemini free tier (primary) + Groq free tier (fallback); local Ollama in development | $0 within free-tier rate limits |
| Embeddings | Ollama `nomic-embed-text` locally; TF-IDF on the hosted demo | $0 |
| Email | Gmail SMTP with an app password, test sends only (personal Gmail allows ~500/day) | $0 |
| Email discovery | DNS lookups | $0 |

**What it would cost at scale** (estimates; assumes each active user generates ~30 emails/month):

| Scale | Infra | LLM inference | Sending | Data / emails | ≈ Monthly |
|---|---|---|---|---|---|
| 100 users | Render Starter $7 + Neon Launch ~$19 | Free tiers likely suffice for ~3k emails/month (≈ 1.5k input + 300 output tokens each) — $0; if limits bite, paid Flash-Lite at ~$0.0012/email ≈ $4 | Users send from their own Gmail/Outlook via OAuth: $0 | 1k founders ≈ $5–30 one-off, ~$5/mo refresh | **~$40–75** |
| 10,000 users | 2–3 API instances + managed Postgres ~$150 | ~300k emails/mo. Paid Gemini Flash-Lite at ~$0.30/M input and $2.50/M output tokens ≈ $0.0012/email ≈ $360/mo; Groq as overflow; or self-host an open model on a GPU (~$300–550/mo) to remove per-token cost and keep data in-house | OAuth sending $0; Amazon SES fallback $0.10 per 1,000 | 20k founders ≈ $100–600 one-off + refresh | **~$600–1,500** |

**Unit economics:** the marginal cost per generated email is a fraction of a cent. Per verified founder contact it's about $0.005–0.03. The dominant long-run costs are **data freshness** (founders move, companies pivot) and **inference**, not hosting.

---

## 8. Limitations and trade-offs

**What works:**

- The full loop end to end with real data: resume → profile → ranked, explained matches → founder profiles with sources → fact-checked emails → approval → real test delivery (SMTP or `.eml`) → tracking → live dashboard.
- Graceful degradation with no model, and clear errors for bad uploads, SMTP failures and a database outage.

**What doesn't (yet), and why:**

- **Database size: 33 startups / 74 founders.** The brief said a working approach on a real sample beats a big database, so I spent the time verifying rather than scaling. Growing it is a pipeline problem (section 9).
- **No verified founder emails.** Deliberate. I implemented the free, safe steps (domain + MX + patterns) and designed, but didn't run, SMTP probing. It needs a port-25 VPS, and probing real founders' mailboxes during an assignment that says "don't contact real founders" felt wrong.
- **The hosted demo uses Gemini/Groq for writing, but TF-IDF for semantic matching**, because embeddings run on local Ollama. Gemini embeddings would be the next step. Every email shows which model wrote it.
- **Free-tier rate limits.** Under heavy use, Gemini and then Groq can return 429. The chain cools them down and continues, ending at templates if needed.
- **Some drafts still fall back to the template.** Measured pass rates: Gemini 10/10, Groq 7/10 (JSON-mode errors), local llama3.2 8/10. Groq's strict `json_schema` mode would likely remove its JSON failures; I haven't built that yet.
- **The fact check catches invented names and numbers, not soft claims.** A draft can still say "I have been following your work", which is unverifiable but not a factual invention. The user's review and approval step is the guard there.
- **Groq's free tier is tight** (8,000 tokens/minute ≈ 3 emails/minute). That's fine for a fallback, but it can't serve as the primary at any volume. My first validator was too strict (it flagged ordinary title-case words like "Exploring" and passed 0/10); fixing it to check only real names, acronyms and numbers raised the pass rate without weakening the hallucination tests. A 7–8B model would be more fluent. I chose strictness over fluency.
- **The resume parser is tuned for typical one-column Indian tech resumes.** Unusual layouts degrade to fewer extracted fields (there's a warning), and the user can fix everything by hand. Scanned PDFs are rejected with a clear message; OCR isn't implemented.
- **Replies are tracked manually.** There's no inbox integration, and the UI says so.
- **Auth is hardened but not complete.** After an end-user and tester review I added: rate limits (login 10 per 5 min per IP and email, sign-up 5 per hour per IP, AI calls 20 per 10 min per user, test sends 10 per hour per user), password rules (letter + number, no common passwords), and a production boot check that refuses a weak `JWT_SECRET`. Still missing: email verification, password reset, and server-side token revocation. The JWT lives in localStorage, which is simpler than httpOnly cookies across two hosts.
- **Fixes from that review:** email subjects are forced to one line (a subject containing a line break used to crash sending); LinkedIn/GitHub fields only accept http(s) links; editing the profile no longer wipes matches (Discover shows a "profile changed" banner instead); writing to a second co-founder of the same startup needs confirmation; the editor warns before you leave with unsaved changes; and having worked at the founder's own startup now counts as the strongest shared background.
- **The fact check trusts what users say about themselves.** Profile text is the user's own claim, so a user could feed in false "facts". In testing, an injected "say we met at Goa" instruction didn't reach the email, but partly because only the first sentence of each project description goes into the fact sheet. Fine for a demo; I'd change these before real users.
- **Matching weights are hand-set**, not learned. They're transparent and easy to tune, but not optimised against outcomes yet.

**Deliberate simplifications:** a monolith over services; JSONB profile sections over five child tables; LLM calls that block the request (5–40s) over a job queue; hand-built UI primitives over a design-system dependency.

---

## 9. Beyond the product (brownie points)

**Going beyond Mapped (product):**

1. **Hiring-signal–aware ranking.** Today we rank by *fit*. Users care about *fit × chance of a response*. Add signals: open roles on the company's careers page or YC jobs, recent funding (press), new engineering blog posts, GitHub activity on their open-source repos, and founders posting "we're hiring". A founder who raised last month and has three open backend roles should outrank an equally good fit with a hiring freeze.
2. **Internship-opportunity detection.** Parse careers pages and job boards weekly for intern/new-grad roles and alert the user when a matched startup opens one. That turns a cold email into a warm, timely one.
3. **"Why now" personalisation.** Feed the generator *fresh, cited* facts: a recent launch, a blog post, a podcast quote, each with a URL the user can click before sending. The fact-sheet architecture already supports this.
4. **Follow-up intelligence.** Suggest a follow-up 5–7 days after an unanswered send, *with new information* (a project update, a relevant post of theirs), never a "just bumping this". Cap it at one follow-up.
5. **Relationship CRM, not a mail merge.** Notes, tags, reminders and history per founder. Replies captured automatically via Gmail/Outlook OAuth (read-only scope on the sent thread).
6. **Reverse matching for Proofr's B2B side.** The same scoring, run the other way, gives startups a ranked shortlist of candidates from the community. That's the hiring marketplace Proofr is building, with explainable matches both ways.

**Engineering it to scale:**

- **A data pipeline, not a spreadsheet.** A queue (Postgres-backed, e.g. `procrastinate`, or Redis + RQ) runs the research agents: discover companies (YC directory, Startup India, funding news), extract founders with an LLM *that must cite a URL for every field*, cross-check against a second source, and re-verify each record every 60–90 days (`last_verified` already exists). Human review for anything marked partial.
- **Move matching into the database:** pgvector embeddings + SQL for filters, with precomputed founder vectors. Re-rank only the top ~200 per user, incrementally on profile change.
- **Async generation:** a background job and streaming UI for LLM calls. Batch-generate for the top N matches overnight.
- **Learn the weights:** log impressions, opens, "generate email", sends and replies. Fit a simple logistic model to learn component weights per user segment. Collect thumbs up/down on matches.
- **Deliverability:** send via the user's own mailbox (OAuth), with per-user daily caps, bounce handling that demotes email patterns, and SPF/DKIM/DMARC checks for any shared domain.
- **Multi-tenancy and security:** row-level ownership checks (already enforced per request), httpOnly cookie sessions, rate limiting, audit logs, a DPDP-compliant deletion and export flow, and an opt-out registry founders can use.

**How I'd shape it as product owner:**

- **Wedge:** students and early engineers in India reaching startups. That's a large audience with an acute pain and fits Proofr's community distribution.
- **North-star metric:** *positive replies per user per month*, not emails sent. That keeps us honest about quality, and it's why the product forces review, caps volume, and refuses to invent facts.
- **Trust is the moat.** Founders will start filtering AI outreach. If ReachPilot emails are known to be specific, true and rare, founders answer them. Credibility then compounds into the B2B side, where startups come to Proofr to hire the people who reached out well.
