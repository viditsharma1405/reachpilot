# ReachPilot

**Find the right founders. Build meaningful connections. Get your next opportunity.**

ReachPilot is an AI-assisted cold-outreach tool for reaching founders of **Indian startups**. You add your background (PDF resume or manual entry). It ranks founders from a hand-researched database by how relevant they are to you, explains every match, and drafts a short, **fact-checked** email you can edit, approve, send as a test to yourself, and track.

Built for the Proofr Founding Full-Stack Tech Internship assignment, using [mpped.com](https://mpped.com) as a reference. It's an original implementation: no code or UI copied, no paid APIs, no API keys.

> **Test mode only.** Emails are delivered *only* to the server-configured `TEST_RECIPIENT`. The send path never reads a founder's address and refuses any recipient on a startup's domain.

- **Methodology (all 9 required sections):** [`docs/methodology.md`](docs/methodology.md)
- **Architecture:** [`docs/architecture.md`](docs/architecture.md)
- **Database & founder-email note for the submission form:** [`docs/submission.md`](docs/submission.md)

---

## Features

| | |
|---|---|
| **Auth** | Register, log in, log out. bcrypt password hashing, JWT bearer tokens, protected routes. |
| **Profile & resume parsing** | PDF upload (validated: type, size, magic bytes, encryption, text layer). PyMuPDF extraction → rule-based parser → optional local LLM structuring → **grounding filter** that drops anything not present in the PDF. Everything is editable. A sample resume is bundled for demos. |
| **Indian startup database** | **33 startups, 74 founders, 227 cited sources**, verification status and date on every record, live MX status per domain. Zero guessed emails. |
| **Matching engine** | `0.35·Skill + 0.25·Industry + 0.20·Role + 0.20·Experience + bonus(≤10)`. Keyword and taxonomy overlap + semantic similarity (local `nomic-embed-text` embeddings, TF-IDF fallback) + verified shared-background bonus. Score breakdown and factual reasons for every match. Filters: industry, city, stage, target role, minimum score. |
| **Founder profiles** | Background, education, past companies, company details, sources, verification badges, "not publicly available" labels, co-founders, and a live **email-discovery** panel (MX lookup + clearly-labelled pattern guesses). |
| **Email generation** | Fact sheet → local LLM (`llama3.2`) → validator (proper nouns and numbers must come from the fact sheet, no clichés, 60–170 words) → retry → deterministic template fallback. Shows which path ran, the personalisation choices, and the exact fact sheet. Edit, regenerate (warm/direct/formal), copy, save, approve. |
| **Test sending** | Preview + confirmation → SMTP (e.g. Gmail app password) or a local `.eml` outbox. Errors recorded; attempts counted. |
| **Outreach tracking** | Draft → Approved → Sent (test) → Replied / Follow-up / Rejected, with enforced transitions, duplicate prevention (one outreach per founder), notes, and a full event timeline. |
| **Dashboard** | Live counts (startups, founders, recommendations, drafts, approved, sent, follow-ups, replies), funnel chart, top matches, recent activity, database coverage. |

## Screenshots

Run the app locally (below) and open `http://localhost:3000`. To add screenshots to this README, capture the Discover page, a founder profile and the email editor into `docs/screenshots/`.

## Tech stack

- **Frontend:** Next.js 14 (App Router), React 18, TypeScript, Tailwind CSS, shadcn-style components, lucide-react, Recharts, sonner
- **Backend:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, PyMuPDF, scikit-learn, dnspython, bcrypt, PyJWT
- **Database:** PostgreSQL (local, or Neon free tier)
- **AI (optional, local, open-source):** Ollama with `llama3.2` (3B) and `nomic-embed-text`
- **Tooling:** uv, pytest, ESLint

## Architecture

```
Next.js (Vercel) ──JWT/REST──▶ FastAPI modular monolith (Render)
                                 ├─ routers: auth · profile · directory · matching · emails · dashboard
                                 ├─ services: resume_parser · matching · email_generator · email_sender(test-only)
                                 │            email_discovery · outreach · profile
                                 ├─▶ PostgreSQL (Neon) via SQLAlchemy + Alembic
                                 ├─▶ Ollama (optional; falls back to templates + TF-IDF)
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
│   └── tests/               # 19 API tests + sample resume generator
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
uv run python -m seed.seed --check-mx   # load 33 startups / 74 founders + live MX lookups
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

### 4. Optional: local AI

```bash
ollama pull llama3.2
ollama pull nomic-embed-text
ollama serve
```

With Ollama running, resume structuring and email drafting use the local model, and matching uses embeddings. Without it, the app falls back automatically: rule-based parsing, template emails, TF-IDF. The header badge shows which mode is active.

## Environment variables

| Variable | Purpose | Default |
|---|---|---|
| `DATABASE_URL` | Postgres URL (`postgres://` and `postgresql://` are both accepted) | `postgresql+psycopg://localhost:5432/reachpilot` |
| `JWT_SECRET` | Token signing secret (**set a long random value**) | dev-only placeholder |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins | `http://localhost:3000` |
| `LLM_ENABLED` / `OLLAMA_BASE_URL` / `OLLAMA_MODEL` / `OLLAMA_EMBED_MODEL` | Local model config | `true` / `http://localhost:11434` / `llama3.2` / `nomic-embed-text` |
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
cd backend && uv run pytest -q          # 19 tests
cd frontend && npx tsc --noEmit && npm run lint && npm run build
```

The tests cover registration and login; resume extraction (and that no skill is invented); invalid, empty, corrupted, scanned and non-PDF uploads; empty profiles; ranking order and that each score equals the documented formula; filters; commonality detection; founder profiles and email discovery; generation, duplicate prevention, edit/approve/re-approve, test send, status transitions, and that sent emails are immutable; cross-user access; SMTP failure; a missing or unsafe test recipient; model unavailable, hallucinating and malformed-JSON paths; and database outage → 503.

## Deployment (free tiers)

1. **Database — Neon:** create a project and copy the connection string.
2. **Backend — Render** (Web Service from this repo):
   - root directory `backend`
   - build: `pip install uv && uv sync --frozen`
   - start: `uv run alembic upgrade head && uv run python -m seed.seed && uv run uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - env: `DATABASE_URL`, `JWT_SECRET`, `CORS_ORIGINS=https://<your-app>.vercel.app`, `LLM_ENABLED=false`, `EMAIL_BACKEND=smtp` + SMTP vars + `TEST_RECIPIENT`
3. **Frontend — Vercel:** import the repo, root directory `frontend`, env `NEXT_PUBLIC_API_URL=https://<your-backend>.onrender.com`.

The hosted demo runs without a model (template + TF-IDF). The full AI path is available locally.

## Known limitations

- **Small, deep database:** 33 startups / 74 founders, prioritising verification over volume.
- **No verified founder emails:** MX checks and pattern generation are implemented; SMTP probing and paid verifiers are designed but not run (see methodology §3).
- **The 3B local model sometimes fails the strict fact check** (8/10 drafts passed on the sample profile); failures fall back to the fact-only template. Safety over fluency.
- **Resume parser** is tuned for one-column tech resumes. No OCR for scanned PDFs.
- **Replies are tracked manually.** No inbox integration.
- **Demo-grade auth:** no email verification or password reset; JWT in localStorage.
- **LLM calls block the request** (5–40s locally). A job queue would fix this.
