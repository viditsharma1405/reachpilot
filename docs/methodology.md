# ReachPilot — Methodology

*A cold-outreach tool for reaching founders of Indian startups. Proofr Founding Full-Stack Tech Internship assignment.*

**Links:** Tool: https://reachpilot-gamma.vercel.app · Code: https://github.com/viditsharma1405/reachpilot · Screenshots: `docs/screenshots/` in the repo

---

## 1. Approach

**The problem.** Mapped's insight is that a cold email works when it's built on something real the sender and receiver share. The brief asks for that loop, but for startups in India, with my own database and no paid AI. For a student or early-career engineer the hard parts are: (1) knowing *which* founders are relevant and why, (2) actually reaching them, and (3) writing something personal without it sounding generated, or worse, making things up.

**What I took from Mapped.** I studied Mapped's public product walkthrough. Three things stood out:
- Its onboarding asks questions a resume can't answer: *where did you grow up*, *which high school*, *what do you spend real time on outside work*.
- Its ranked list has a **Connection** column (a sports team, a school) next to each person.
- Its sample email opens with that connection, which is the whole point.

I copied the *idea*, not the interface. ReachPilot asks the same kind of questions (hometown, activities), and connections drive both the ranking bonus and the email opener. I deliberately did *not* copy Mapped's "send at scale" framing: ReachPilot nudges you away from writing to several co-founders of the same startup.

**What I built.** A working web app that covers the whole flow:

| Step | ReachPilot |
|---|---|
| Add your background | PDF resume → structured profile (education, experience, projects, skills, LinkedIn/GitHub, including links hidden behind icons) + a few personal answers. Everything is editable. A new resume replaces the resume sections, with Undo. |
| Find the right people | 132 founders across 57 Indian startups, each with a 0–100 score, a visible breakdown, plain-English reasons, and the strongest genuine connection. |
| Profile view | Background, education, past companies, company details, cited sources, verification labels, and a live email-discovery panel. |
| Review and send | A fact-checked draft → edit, regenerate, approve → a test send to *your own* inbox, or open it as a Gmail draft with no recipient. |
| Track outreach | Draft → approved → sent (test) → replied / follow-up / rejected, with an event timeline and a live dashboard. |

**Decisions that shaped it.**
1. **Trust is the product.** Every record cites sources, no email is invented, and the email writer can only use facts it's given.
2. **Deterministic where it matters, AI where it helps.** Ranking is a transparent formula. The LLM only structures resumes and writes prose, and both have non-AI fallbacks, so the tool runs with no keys at all.
3. **Safe by construction.** The send path never reads a founder address; it can only reach the server's test inbox.

---

## 2. Data sourcing

**The database (verified 5–6 Dec 2026):**
- **57 startups, 132 founders, 394 source citations.**
- **Industries:** SaaS 13, Fintech 9, AI/ML 7, Developer Tools 6, HealthTech 6, EdTech 5, Consumer Tech 5, Deep Tech 3, Climate & Energy 2, Data & Analytics 1.
- **Cities:** Bengaluru 34, Mumbai 7, Chennai 5, Hyderabad 3, Delhi NCR 5 (Gurugram, Noida, New Delhi), Pune 2, Patna 1.
- **Verification:** 83 founders are *verified* and 49 *partially verified* (sources disagreed, or only one source). The second research round added more partial records because I kept thinly-documented co-founders rather than dropping them.
- **Files:** `data/research/` holds the raw cited research and `data/startups.json` is the built dataset (CSV copies alongside).

**How I chose them: companies I'd want to work at as an engineer.** Product companies where an early engineer gets ownership of hard problems: Indian-language LLMs (Sarvam), agent infrastructure (Composio), inference and MLOps (TrueFoundry, Simplismart), open-source dev tools (Hasura, SigNoz, Appsmith, Keploy, Postman), payment rails (Razorpay, Juspay), lean high-scale fintech (Zerodha), global SaaS from Chennai and Hyderabad (Chargebee, Darwinbox, Rocketlane), plus health, education and space companies (Qure.ai, NIRAMAI, PhysicsWallah, Pixxel, Skyroot).

A second round (24 companies) deliberately widened two things the first round lacked. **Cities:** Chennai (Zoho, Kissflow, Agnikul), Pune (Mindtickle, Druva), Hyderabad (Keka), Delhi NCR (Spinny, Pristyn Care, Classplus, Unstop) and Patna (DeHaat). **Non-engineering roles:** consumer, health, education, agritech, manufacturing and climate (Dream11, Jupiter, FamPay, Khatabook, HealthifyMe, Testbook, DeHaat, Zetwerk, Exponent Energy, Ultraviolette). Each record has a `why_selected` line.

I left out companies that moved their base abroad (Atlan, Smallest.ai), were absorbed in acquisitions (Portkey → Palo Alto Networks; Setu → Pine Labs), or whose founder details I couldn't corroborate.

**How.** Targeted web searches, reading company About/leadership pages, Y Combinator pages, press (YourStory, Inc42, TechCrunch, Entrepreneur India, Business Today), university alumni pages and Wikipedia. Per founder I recorded: designation, a short factual background, education and past employers, expertise, and, only where a source states it, **hometown and notable activities** (e.g. Composio's founders met at a Physics Olympiad camp; Pixxel's founders were on a student satellite team). These fields power Mapped-style connections.

**Rules.**
- **No fabrication.** An unknown field stays empty and shows as *"Not publicly available"*.
- **Conflicts are flagged, not guessed.** Rapido's Aravind Sanka has conflicting education sources, so his education is empty and the record is marked partial.
- **Stale facts were caught.** Whatfix's CEO changed in September 2026; the record follows the company's own release.
- **No scraping against terms.** No LinkedIn scraping and no logged-in pages. The only automation is DNS lookups.

`python3 data/build_dataset.py` validates every record (required fields, sources on every founder) and rebuilds the files. `uv run python -m seed.seed --check-mx` loads them into Postgres and runs live MX lookups.

---

## 3. Email-finding method

**Principle:** never present a guess as a fact. Each founder has an `email_status`:
- `not_found`
- `pattern_evidence`: the company's email format is known
- `public_listed`
- `verified`

Only `public_listed` or `verified` addresses should ever be sendable.

### What I ran on the real sample (57 companies, 132 founders)

| Step | Result |
|---|---|
| **1. Mail domain** from the company site (it isn't always the web domain: Juspay's site is `juspay.io`, its mail is `juspay.in`) | 57/57 resolved |
| **2. Live DNS MX check** | **57/57 accept mail: 46 Google Workspace, 8 Microsoft 365, 3 behind other gateways** (Trend Micro, Barracuda, Zoho's own servers) |
| **3. Search for publicly listed founder addresses** | **0 found.** None of the founders I checked publishes a personal address; data-broker sites only show masked ones, which I did not use. This is the normal case, and why a pattern step is needed. |
| **4. Company email-format evidence** from public format pages of contact-data providers | **Found for 9 of 57 companies; 2 with cross-source consensus** (Razorpay and Zerodha: `first.last@`, 3 sources each). Postman and BrowserStack sources conflict. |
| **5. Candidate ranking** | The company's format ranks first; the other 7 common patterns follow, by a generic prior |
| **6. SMTP mailbox check** (implemented, off by default) | **Port 25 was blocked** from my network: connections to Google's and Microsoft's MX timed out. This confirms SMTP checks need a dedicated server. |

**The finding that changed the design.** My first version ranked `first@domain` highest for everyone, which is what most small startups use. The format evidence showed that's wrong for the larger companies in my sample: Razorpay, Zerodha, Postman and Hasura use `first.last@`, Appsmith uses `flast@`, while SigNoz, TrueFoundry and BrowserStack lean towards `first@`. Now the guesses are re-ranked per company, and the source is shown in the UI. Caveat: founders sometimes use a shorter address than employees, so a format match is still only *likely*, never *verified*.

### SMTP verification (implemented, needs the right host)

`email_verifier.py` connects to the MX and sends `EHLO`, then `MAIL FROM`, then probes a **random, certainly-nonexistent address** first:
- If the random address is **accepted**, the domain is **catch-all** and nothing can be confirmed. Result: *risky*.
- Otherwise it probes the candidate: `250` = deliverable, `550/551/553` = undeliverable, `4xx` = greylisting, retry later.

It never sends `DATA`, so no email is delivered. It is tested with a scripted SMTP server.

In production: run it from a small VPS with port 25 open and proper reverse DNS. Probe slowly (one domain every few seconds) and stop at the first hit. Expect Google Workspace domains (46/57 here) to answer usefully. Microsoft 365 often accepts first and bounces later, so treat it as *risky* unless confirmed another way.

### Proposed (not built)
- A crawler that respects `robots.txt` for each company's own site and the founder's own pages (press pages, blogs, talks), storing any address with its source URL.
- A bounce feedback loop: a hard bounce demotes that pattern for that domain.
- A paid verifier only for the unresolved remainder.

### Privacy and legal
- A work email is personal data under India's **DPDP Act 2023**: collect it for one purpose, honour deletion and opt-out, never resell it.
- Outreach must be one-to-one, human-approved and relevant (ReachPilot enforces approval, one email per founder, and a warning before writing to a second co-founder).
- No LinkedIn scraping, and no harvesting emails from GitHub commit data (GitHub's terms forbid using it for unsolicited email).
- Sending from the user's own mailbox is more honest, and protects deliverability for everyone else.

### Cost per 1,000 founders

Assumptions: the domain is known; about 15% of founders have a public address; about 3 SMTP probes per remaining founder; about 25% of domains are catch-all or Microsoft 365.

| | Self-hosted | + paid fallback |
|---|---|---|
| Format evidence and public-page crawl | ~$0 (one VPS) | ~$0 |
| MX lookups | $0 | $0 |
| SMTP probes (~2,500) | VPS with port 25: **~$5–6/month** | — |
| Verifier for catch-all / M365 (~750 checks) | — | ~$3–8 |
| Finder API for the rest (~150) | — | ~$5–15 |
| **Total** | **≈ $5–6 (₹450–550)** | **≈ $15–30 (₹1,300–2,600)** |
| Expected yield | ~65–75% verified or public; the rest marked *risky* | ~80–90% |

*Vendor prices are approximate entry-tier list prices; check them before buying. Fully outsourcing to a finder API costs roughly $30–100 per 1,000.*

---

## 4. Matching and personalisation

### Ranking

```
Score = w_skill·Skill + w_industry·Industry + w_role·Role + w_experience·Experience + ConnectionBonus (≤ 10)
```

Engineering candidates get weights 0.35 / 0.25 / 0.20 / 0.20. **Product, design, growth and founder's-office candidates get 0.20 / 0.30 / 0.25 / 0.25**, because a tech stack says little about them. This lifted the product-manager test profile's best match from 57 to 70, with fintech companies they'd actually target. Each component is 0–100:

- **Skill:** 70% overlap between the candidate's skills and the startup's skills (its technology, focus and founder expertise), via a ~90-entry canonical taxonomy (`Postgres` → `PostgreSQL`, `LangGraph` → `AI Agents`) + 30% semantic similarity.
- **Industry:** stated industries and interests mapped onto a 10-industry taxonomy, plus semantic similarity.
- **Role:** each target role maps to a role family with signature skills and industries; the best family counts.
- **Experience:** 60% semantic similarity between the candidate's projects and jobs and the company + 40% the share of the startup's skills the candidate has *actually used*.
- **Connection bonus:**
  - **+6** (strong): same school, same past employer, *you worked at their startup*, same hometown, or the same activity (e.g. Physics Olympiad).
  - **+2** (network): same institute family on a different campus (IIT Madras and IIT Bombay).
  - **+3**: a preferred city.

**Version 2 improvements** (driven by the benchmark below):
- **Rare skills count more.** Skill overlap is weighted by inverse document frequency across startups, so sharing *ClickHouse* or *Haskell* beats sharing *Python*.
- **Related skills earn half credit** (React ≈ Next.js, PyTorch ≈ Deep Learning, Kafka ≈ Data Engineering), via a ~60-entry related-skills map.
- **The right person, not just the right company.** A *contact fit* score (CTO / technical co-founder for engineers; CEO, CPO or COO for business roles) is blended into Role, shown in the breakdown, and explained ("As Co-founder & CTO, Abhishek is the right first contact…").
- **One founder per company first.** Results list each startup's best contact, then the other co-founders. This matches how people should reach out, and it spreads interest across startups instead of piling onto one founding team.

Semantic similarity uses local embeddings (`nomic-embed-text` via Ollama), or TF-IDF when unavailable, rescaled across the founder pool so the top founder doesn't automatically score 100. Every reason shown in the UI is emitted by the same computation, and the UI shows the breakdown. A test checks that each score equals the formula.

### Measuring the matcher

`backend/scripts/eval_matching.py` runs 6 personas (AI engineer, fintech backend engineer, consumer PM, data engineer, hardware/embedded engineer, edtech growth marketer) against the full database. Each startup gets a rule-based relevance label (0/1/2) from its industry and focus, written independently of the scoring code. It's a sanity benchmark, not ground truth: real labels should come from shortlists, sends and replies.

| Metric (mean of 6 personas) | v1 | **v2** |
|---|---|---|
| NDCG@10 (ranking quality over distinct startups) | 0.921 | **0.937** |
| Startup precision@10 (vs. achievable with this database) | 0.945 | **0.963** |
| Diversity: distinct startups in the top 10 | 5.5 | **10.0** |
| Best-contact rate: the first founder shown is the most suitable co-founder | 0.833 | **0.967** |
| MRR (first clearly relevant result) | 1.0 | 1.0 |

Raw founder-level precision fell (0.72 → 0.50) because v1 filled the top 10 with several co-founders of the same company. With one founder per company, the ceiling is how many relevant startups exist: only 5 consumer and 5 edtech companies. Against that ceiling, v2 reaches the maximum for 5 of 6 personas.

### Keeping each email true

1. **Fact sheet:** the only facts the writer may use. From the candidate: name, education, latest role, the project that best fits *this* startup, skills, and the target role best suited to this startup. From the founder and company: public facts only. Plus overlaps and verified connections.
2. **Model** (Gemini → Groq → local Llama, see §5) writes JSON (subject, body) under explicit rules.
3. **Checks:**
   - every name, acronym and number in the draft must appear in the fact sheet (curly quotes and odd hyphens are normalised first)
   - no clichés
   - **no unverifiable claims about the sender** ("I've been following your work", "huge fan")
   - 60–170 words, greeting uses the founder's name
4. **Repair by deletion:** if only one or two sentences break the rules, they're deleted (never rewritten) and the draft is re-checked. Deleting can't invent anything.
5. **Fallback:** otherwise a template builds the email from the same facts. Its wording varies per founder, so co-founders don't receive identical text. The UI shows which path ran, what was personalised, and the full fact sheet.

**Measured on 6 Dec 2026**, 3 candidate profiles (AI engineer, product manager, data engineer) × their top 10 founders, each provider on its own, paced inside free-tier limits:

| Provider · model | Drafts passing all checks | Of which repaired by deleting a sentence | Median time | Median length |
|---|---|---|---|---|
| Gemini · `gemini-3.5-flash-lite` (primary) | **30 / 30** (10/10 per profile) | 7 (mostly "I've been following your work") | 1.5 s | 103 words |
| Groq · `openai/gpt-oss-120b` (fallback) | **27 / 30** | 4 | 1.3 s | 102 words |
| Ollama · `llama3.2` 3B (offline) | 8 / 10 (earlier run, 1 profile, before repair existed) | — | ~10–25 s | — |

All 3 Groq failures fell back to the fact-only template: two were Groq JSON-mode errors, one was an invented phrase ("API-driven") spread across sentences. No unchecked draft ever reaches the user. Script: `backend/scripts/eval_email_quality.py`; raw results: `eval_results.json`.

Earlier evaluation runs exposed real bugs, which I fixed: typographic quotes (`I’m`) and non-breaking hyphens (`15‑minute`) were being flagged as invented facts.

---

## 5. Tools and AI used

| Tool / model | Used for | Why |
|---|---|---|
| **Claude Code** (agentic coding assistant) | Pair-programming, test writing, browser testing, research assistance, doc drafting | Speed under a 2-day deadline. I made the product and architecture calls, reviewed the code, and checked every data record against its sources. |
| **Gemini API** `gemini-3.5-flash-lite` (free tier) | Primary model: resume structuring and email drafting | Most natural writing in my tests, native JSON output, a free tier with no end date. |
| **Groq** `openai/gpt-oss-120b` (free tier, open-weight) | Fallback when Gemini is rate-limited or down | A different vendor gives real redundancy. Its free tier is ~3 emails/minute (8k tokens/min), so it's a fallback only. |
| **Ollama** `llama3.2` (3B) + `nomic-embed-text` | Offline fallback; local embeddings for matching | Open-source, runs on a laptop, no key. |
| scikit-learn TF-IDF, PyMuPDF, dnspython | Fallback similarity; PDF text and hyperlinks; MX lookups | Small, reliable, free. |

**API keys are optional.** With none set, the app runs fully on rule-based parsing, templates and TF-IDF, which keeps the brief's "no API keys needed" true for anyone running the repo. Keys live only in server env vars, are never logged (a test checks this) and are never committed. With cloud models enabled, resume text goes to Google or Groq, and free-tier prompts may be used to improve Google's products. That's fine for a demo; for real users I'd use paid tiers or local-only mode.

---

## 6. Tech stack and architecture

```
Next.js 14 (Vercel) ──JWT/REST──▶ FastAPI modular monolith (Render)
                                    routers → services → SQLAlchemy models
                                    ├─▶ PostgreSQL (Neon) + Alembic migrations
                                    ├─▶ LLM chain: Gemini → Groq → Ollama → template
                                    ├─▶ DNS MX lookups / SMTP verifier (off by default)
                                    └─▶ SMTP or .eml outbox → TEST_RECIPIENT only
```

**Why this stack.**
- **FastAPI + Pydantic:** typed validation for requests *and* LLM output, and Python's PDF/ML/DNS libraries.
- **Next.js + Tailwind:** a polished UI on Vercel's free tier.
- **Postgres:** real constraints (one outreach per founder per user is a unique key).
- **A modular monolith,** not microservices.

**Data model:**
- `users` (with a token version for real logout)
- `candidate_profiles` (JSONB sections, hometown, activities)
- `startups` (sources, verification, MX, email-format evidence)
- `founders` (cited facts, email status)
- `match_results` (score, components, reasons)
- `outreach` (draft, status, timestamps, errors, fact sheet used)
- `outreach_events` (audit trail)

**API:** auth (register/login/logout), profile and resume, startups, founders and email discovery, recommendations with filters, email generate/edit/approve/send-test, outreach status, dashboard, system status. Interactive docs are at `/docs`.

**Engineering safeguards:**
- **Rate limits:** login, sign-up, AI calls and test sends.
- **Auth:** password rules, logout that revokes tokens on the server, and a production boot check for a strong `JWT_SECRET`.
- **Input:** single-line email subjects, http(s)-only links.
- **UX:** an unsaved-changes guard.
- **Tests:** **62 API tests** cover the full flow and the edge cases (bad uploads, empty profiles, duplicates, model down/hallucinating/malformed/rate-limited, SMTP failure, unsafe recipients, database down, cross-user access) with no network calls. The frontend type-checks, lints and builds, and every screen was exercised in a browser.

---

## 7. Costs

**Today: $0/month.** Vercel Hobby, Render free (sleeps when idle; ~30–50s cold start), Neon free (0.5 GB; our data is < 5 MB), Gemini and Groq free tiers, Gmail SMTP for test sends, DNS lookups.

**At scale** (estimates; ~30 emails per active user per month, ~1.5k input + 300 output tokens per email):

| Users | Infra | AI | Sending | Data | ≈ / month |
|---|---|---|---|---|---|
| 100 | Render $7 + Neon ~$19 | Free tiers likely suffice (~3k emails) | Users send from their own Gmail via OAuth: $0 | ~$5 refresh | **~$30–50** |
| 10,000 | ~$150 | Paid Flash-Lite ≈ $0.0012/email ≈ **$360**, or a self-hosted open model on one GPU (~$300–550) | OAuth $0; SES fallback $0.10/1k | ~$100–600 one-off + refresh | **~$600–1,500** |

For comparison, Mapped charges $49.99/month for 1,000 drafts. Our marginal cost per draft is about a tenth of a cent. The real long-run costs are **data freshness** and inference.

---

## 8. Limitations and trade-offs

**What works:** the full flow end to end on real data, graceful degradation with no AI, live email-format evidence and MX checks, and measured model quality.

**What doesn't (yet):**
- **No verified founder emails.** I proved the free steps on the real sample and built the SMTP verifier, but my network blocks port 25. Verifying real founder mailboxes during an assignment that says "don't contact founders" also felt wrong.
- **Mid-sized, deep database** (57/132), chosen to verify rather than scale. Format evidence covers 9/57 companies, personal facts 12/132 founders, LinkedIn URLs 0. Only one data-infrastructure company, so data-engineering candidates get few strong matches.
- **Single verification date.** No refresh pipeline yet.
- **The fact check covers names, numbers and known claim phrases,** not every subtle exaggeration. Human approval is the last guard.
- **Hand-set weights,** sanity-checked on three profiles, not learned from outcomes.
- **Auth is hardened but incomplete:** no email verification or password reset.
- **Rate limits live in process memory** (fine for one instance).
- **All users' test sends go to one inbox.**
- **The hosted demo uses TF-IDF** (Ollama embeddings only run locally).
- **LLM calls block the request** (~2–10s, with a progress indicator).

---

## 9. Beyond the product (brownie points)

**Product:**
1. **Rank by fit × chance of a reply.** Add hiring signals (open roles on careers pages and YC jobs, recent funding, new engineering posts, open-source activity).
2. **Internship radar:** alert when a matched startup opens intern or new-grad roles.
3. **"Why now" facts with links:** a recent launch or talk, cited, fed into the fact sheet.
4. **One honest follow-up** after 5–7 days, with new information.
5. **A relationship CRM** with replies captured via Gmail/Outlook OAuth.
6. **Reverse matching for Proofr's hiring side:** the same scoring ranks candidates for startups, explainable in both directions.

**Engineering at scale:**
- **A research pipeline** where an LLM agent must cite a URL per field, a second source cross-checks it, and records are re-verified every 60–90 days.
- **pgvector** for matching.
- **A job queue** for generation, with batch drafts overnight.
- **Learn weights** from outcomes.
- **Per-user test inboxes** after email verification.
- **A DPDP-compliant deletion and export flow,** plus an opt-out registry for founders.

**Direction.** The north-star metric is *positive replies per user*, not emails sent. Founders will start filtering AI outreach. If ReachPilot emails are known to be specific, true and rare, founders keep answering them, and that trust is what makes Proofr's hiring side work.
