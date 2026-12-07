# ReachPilot

**Find the right founders. Build meaningful connections. Get your next opportunity.**

ReachPilot is an AI-assisted cold-outreach tool for reaching founders of **Indian startups**. You add your background (PDF resume or manual entry). It ranks founders from a hand-researched database by how relevant they are to you, explains every match, and drafts a short, **fact-checked** email you can edit, approve, send as a test to yourself, and track.

Built for the Proofr Founding Full-Stack Tech Internship assignment, using [mpped.com](https://mpped.com) as a reference. It's an original implementation: no code or UI copied, no paid APIs. AI uses free tiers (Gemini, with Groq as fallback) and is optional: with no keys set, the app still runs end to end.

**Live demo:** https://reachpilot-gamma.vercel.app · API: https://reachpilot-api-9w62.onrender.com/docs  
*(Free-tier hosting: the first request after ~15 min idle takes 30–60 s while the backend wakes up.)*

> **Test mode only.** Emails are delivered *only* to the server-configured `TEST_RECIPIENT`. The send path never reads a founder's address and refuses any recipient on a startup's domain.

- **Methodology (all 9 required sections):** [`docs/methodology.md`](docs/methodology.md)
- **Architecture:** [`docs/architecture.md`](docs/architecture.md)
- **Database & founder-email note for the submission form:** [`docs/submission.md`](docs/submission.md)

---

## Features

| | |
|---|---|
| **Auth** | Register, log in, log out. bcrypt password hashing, JWT bearer tokens, protected routes. |
| **Profile & resume parsing** | PDF upload (validated: type, size, magic bytes, encryption, text layer). PyMuPDF extraction → rule-based parser → optional LLM structuring → **grounding filter** that drops anything not present in the PDF. Everything is editable. A sample resume is bundled for demos. |
| **Indian startup database** | **57 startups, 132 founders, 394 cited sources** across 7 cities, verification status and date on every record, live MX status per domain, company email-format evidence for 9 companies, cited hometowns/activities for connection matching. Zero guessed emails. |
| **Email finding** | Live MX lookup + provider, company-format evidence re-ranks pattern guesses (e.g. `first.last@razorpay.com`), SMTP verifier with catch-all detection (off by default: needs port 25). Guesses are always labelled unverified. |
| **Matching engine** | `0.35·Skill + 0.25·Industry + 0.20·Role + 0.20·Experience + connection bonus(≤10)` (role-aware weights for product/design/growth candidates; rarity-weighted and related-skill overlap; contact fit picks the right co-founder; one founder per company first). Mapped-style connections: same school, employer, hometown, activity, or "you worked at their startup" (+6); same IIT/NIT/BITS network (+2). Keyword and taxonomy overlap + semantic similarity (local `nomic-embed-text` embeddings, TF-IDF fallback) + verified shared-background bonus. Score breakdown and factual reasons for every match. Filters: industry, city, stage, target role, minimum score. |
| **Founder profiles** | Background, education, past companies, company details, sources, verification badges, "not publicly available" labels, co-founders, and a live **email-discovery** panel (MX lookup + clearly-labelled pattern guesses). |
| **Email generation** | Fact sheet → LLM provider chain (Gemini → Groq → Ollama) → validator (proper nouns and numbers must come from the fact sheet, no clichés, no unverifiable claims like "I've been following your work", 60–170 words) → repair by deleting the offending sentence → retry → deterministic template fallback (wording varies per founder). Shows which path ran, the personalisation choices, and the exact fact sheet. Edit, regenerate (warm/direct/formal), copy, save, approve. |
| **Test sending** | Preview + confirmation → SMTP (e.g. Gmail app password) or a local `.eml` outbox. Errors recorded; attempts counted. |
| **Outreach tracking** | Draft → Approved → Sent (test) → Replied / Follow-up / Rejected, with enforced transitions, duplicate prevention (one outreach per founder, and a confirmation before writing to a second co-founder of the same startup), notes, and a full event timeline. Approved emails can be opened as a Gmail draft with no recipient. |
| **Dashboard** | Live counts (startups, founders, recommendations, drafts, approved, sent, follow-ups, replies), funnel chart, top matches, recent activity, database coverage. |

## Screenshots

| Discover: ranked founders, connections, score breakdown | Founder profile: reasons, sources, email-format evidence |
|---|---|
| ![Discover](docs/screenshots/02-discover.png) | ![Founder profile](docs/screenshots/03-founder-profile.png) |
| **Email editor: fact-checked draft, why-this-email, timeline** | **Dashboard: live counts, funnel, top matches** |
| ![Email editor](docs/screenshots/04-email-editor.png) | ![Dashboard](docs/screenshots/06-dashboard.png) |

More in [`docs/screenshots/`](docs/screenshots/): landing page, outreach tracker, startup database.

## Tech stack

- **Frontend:** Next.js 14 (App Router), React 18, TypeScript, Tailwind CSS, shadcn-style components, lucide-react, Recharts, sonner
- **Backend:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, PyMuPDF, scikit-learn, dnspython, bcrypt, PyJWT
- **Database:** PostgreSQL (local, or Neon free tier)
- **AI (optional, free tiers):** Google Gemini (`gemini-3.5-flash-lite`) as primary, Groq (`openai/gpt-oss-120b`, open-weight) as fallback, local Ollama (`llama3.2`) as last resort; `nomic-embed-text` via Ollama for embeddings
- **Tooling:** uv, pytest, ESLint

## Architecture

```
Next.js (Vercel) ──JWT/REST──▶ FastAPI modular monolith (Render)
                                 ├─ routers: auth · profile · directory · matching · emails · dashboard
                                 ├─ services: resume_parser · matching · email_generator · email_sender(test-only)
                                 │            email_discovery · outreach · profile
                                 ├─▶ PostgreSQL (Neon) via SQLAlchemy + Alembic
                                 ├─▶ LLM chain: Gemini → Groq → Ollama (optional; falls back to templates + TF-IDF)
                                 ├─▶ DNS (MX lookups)
                                 └─▶ SMTP / .eml outbox → TEST_RECIPIENT only
```

Details, schema and data flow: [`docs/architecture.md`](docs/architecture.md).

## Repository layout

```
reachpilot/
├── backend/
│   ├── app/{api,core,models,schemas,services,utils}
│   ├── migrations/          # Alembic
│   ├── seed/seed.py         # loads data/startups.json (+ --check-mx)
│   ├── scripts/             # eval_matching.py (NDCG/diversity benchmark), eval_email_quality.py
│   └── tests/               # 62 API tests, eval scripts, sample resume
├── frontend/
│   ├── app/                 # routes: (auth), (app)/dashboard, discover, founders/[id], emails/[id], outreach, ...
│   ├── components/ lib/ types/
├── data/
│   ├── research/batch*.json # raw, cited research
│   ├── build_dataset.py     # validates + builds startups.json / CSVs
│   ├── startups.json · startups.csv · founders.csv
├── docs/  methodology.md · architecture.md · submission.md · sample-resume.pdf
└── .env.example
```

## Local setup

**Prerequisites:** Python 3.12 + [uv](https://docs.astral.sh/uv/), Node 18.18+, PostgreSQL 14+. Optional: [Ollama](https://ollama.com).

```bash
git clone <your-repo-url> reachpilot && cd reachpilot
```

### 1. Database

```bash
createdb reachpilot
```

### 2. Backend

```bash
cd backend
cp ../.env.example .env        # then edit: DATABASE_URL, JWT_SECRET, TEST_RECIPIENT
uv sync
uv run alembic upgrade head    # create tables
uv run python -m seed.seed --check-mx   # load 57 startups / 132 founders + live MX lookups
uv run uvicorn app.main:app --reload --port 8010
```

API docs: <http://localhost:8010/docs>

### 3. Frontend

```bash
cd frontend
echo "NEXT_PUBLIC_API_URL=http://localhost:8010" > .env.local
npm install
npm run dev
```

Open <http://localhost:3000>, create an account, and click **"Try it with a sample resume"** on onboarding.

### 4. Optional: AI providers

Add free API keys to `backend/.env` (they stay on the server and are git-ignored):

```bash
GEMINI_API_KEY=...   # https://aistudio.google.com/apikey
GROQ_API_KEY=...     # https://console.groq.com/keys
```

The backend tries **Gemini first, then Groq, then local Ollama** (if running). A provider that errors or rate-limits is skipped for 60 seconds. If all of them fail, the app falls back to rule-based parsing, fact-only template emails and TF-IDF matching. The header badge and Settings page show the active chain, and each email shows which model wrote it.

For local embeddings (semantic matching) and an offline fallback:

```bash
ollama pull llama3.2 && ollama pull nomic-embed-text && ollama serve
```

**Privacy note:** with cloud providers enabled, resume text and fact sheets are sent to Google/Groq. Google may use free-tier Gemini prompts to improve its products. For real users, use paid tiers with data-use protections, or keep `LLM_PROVIDERS=ollama`.

## Environment variables

| Variable | Purpose | Default |
|---|---|---|
| `DATABASE_URL` | Postgres URL (`postgres://` and `postgresql://` are both accepted) | `postgresql+psycopg://localhost:5432/reachpilot` |
| `JWT_SECRET` | Token signing secret (**set a long random value**) | dev-only placeholder |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins | `http://localhost:3000` |
| `LLM_ENABLED` / `LLM_PROVIDERS` | Turn AI on/off; provider order | `true` / `gemini,groq,ollama` |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | Primary provider (free tier) | — / `gemini-3.5-flash-lite` |
| `GROQ_API_KEY` / `GROQ_MODEL` | Fallback provider (free tier) | — / `openai/gpt-oss-120b` |
| `OLLAMA_BASE_URL` / `OLLAMA_MODEL` / `OLLAMA_EMBED_MODEL` | Local fallback + embeddings | `http://localhost:11434` / `llama3.2` / `nomic-embed-text` |
| `EMAIL_BACKEND` | `file` (writes `.eml` to `OUTBOX_DIR`) or `smtp` | `file` |
| `TEST_RECIPIENT` | **The only address mail can go to** | — (sending disabled if empty) |
| `SMTP_HOST` / `SMTP_PORT` / `SMTP_USERNAME` / `SMTP_PASSWORD` / `SMTP_FROM` | SMTP settings (Gmail: use an **App Password**) | `smtp.gmail.com` / `587` |
| `NEXT_PUBLIC_API_URL` | Frontend → backend URL | `http://localhost:8000` |

Secrets live only in `backend/.env` and `frontend/.env.local`, both git-ignored. Nothing secret is committed.

### Sending a real test email (Gmail)

1. Turn on 2-Step Verification for your Google account and create an App Password (Google Account → Security → App passwords).
2. In `backend/.env`: `EMAIL_BACKEND=smtp`, `SMTP_USERNAME=you@gmail.com`, `SMTP_PASSWORD=<app password>`, `SMTP_FROM=you@gmail.com`, `TEST_RECIPIENT=you@gmail.com`.
3. Restart the backend. Approve an email and click **Send test email**. It arrives with the subject prefix `[ReachPilot TEST]` and a banner naming the intended founder.

## Testing

```bash
createdb reachpilot_test
cd backend && uv run pytest -q          # 62 tests (no network; providers mocked)
cd frontend && npx tsc --noEmit && npm run lint && npm run build
```

The tests cover registration and login; resume extraction (and that no skill is invented); invalid, empty, corrupted, scanned and non-PDF uploads; empty profiles; ranking order and that each score equals the documented formula; filters; commonality detection; founder profiles and email discovery; generation, duplicate prevention, edit/approve/re-approve, test send, status transitions, and that sent emails are immutable; cross-user access; SMTP failure; a missing or unsafe test recipient; model unavailable, hallucinating and malformed-JSON paths; database outage → 503; and the provider chain (Gemini primary, Groq fallback on 429/5xx/timeouts, cool-down, malformed JSON salvage, keys never logged).

**Matching benchmark** (no keys needed): `cd backend && uv run python -m scripts.eval_matching`. It reports NDCG@10, startup precision, diversity and best-contact rate for 6 personas.

**Email quality evaluation** (needs provider keys; paced for free tiers; sends nothing):

```bash
cd backend && uv run python -m scripts.eval_email_quality gemini groq   # writes scripts/eval_results.json
```


## Deployment (free tiers)

1. **Database — Neon:** create a project and copy the connection string.
2. **Backend — Render** (Web Service from this repo):
   - root directory `backend`
   - build: `pip install uv && uv sync --frozen`
   - start: `uv run alembic upgrade head && uv run python -m seed.seed && uv run uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - env: `DATABASE_URL`, `JWT_SECRET`, `CORS_ORIGINS=https://<your-app>.vercel.app`, `GEMINI_API_KEY`, `GROQ_API_KEY`, `LLM_PROVIDERS=gemini,groq`, `EMAIL_BACKEND=smtp` + SMTP vars + `TEST_RECIPIENT`
3. **Frontend — Vercel:** import the repo, root directory `frontend`, env `NEXT_PUBLIC_API_URL=https://<your-backend>.onrender.com`.

The hosted demo uses Gemini/Groq for writing and extraction. Semantic matching there uses TF-IDF, because Ollama embeddings only run locally.

## Known limitations

- **Mid-sized, deep database:** 57 startups / 132 founders across 7 cities, prioritising verification over volume (49 founders partially verified).
- **No verified founder emails:** MX checks and pattern generation are implemented; SMTP probing and paid verifiers are designed but not run (see methodology §3).
- **Drafts that fail the fact check fall back to the template.** Measured on 3 profiles × top 10 founders: Gemini 30/30 (7 repaired by deleting one sentence), Groq 27/30. Details in methodology §4.
- **The fact check catches invented names and numbers, not soft claims** ("I've been following your work"). Human review covers those.
- **Free-tier rate limits:** Groq allows 8,000 tokens/min (≈ 3 emails/min). Under heavy use, requests move down the chain to Ollama or templates.
- **Resume parser** is tuned for one-column tech resumes. No OCR for scanned PDFs.
- **Replies are tracked manually.** No inbox integration.
- **Auth is hardened but not complete:** rate-limited login and sign-up, password strength rules, and a server that won't boot in production with a weak `JWT_SECRET`. Still missing: email verification, password reset, and server-side logout (a token stays valid for up to 24 hours).
- **Rate limits are in-process memory:** correct for a single instance (Render free tier). With several instances they'd need Redis.
- **Test sends share one inbox:** every user's test emails go to the server's `TEST_RECIPIENT` (capped at 10 sends per user per hour).
- **LLM calls block the request** (~2–10s with cloud providers, 5–40s locally). A job queue would fix this.
