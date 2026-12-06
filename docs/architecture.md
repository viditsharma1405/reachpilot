# ReachPilot — Architecture

## System overview

```mermaid
flowchart LR
  subgraph Client
    UI[Next.js 14 app<br/>TypeScript · Tailwind]
  end
  subgraph API[FastAPI modular monolith]
    R[Routers<br/>auth · profile · directory<br/>matching · emails · dashboard]
    S[Services<br/>resume_parser · matching · email_generator<br/>email_sender · email_discovery · outreach]
    C[Core<br/>config · database · security]
  end
  DB[(PostgreSQL<br/>Alembic migrations)]
  OL[Ollama local<br/>llama3.2 · nomic-embed-text]
  DNS[(DNS MX)]
  MAIL[SMTP or .eml outbox<br/>TEST_RECIPIENT only]
  UI -- JWT / REST --> R --> S --> C
  S --> DB
  S -. optional .-> OL
  S --> DNS
  S --> MAIL
```

**One deployable backend** with clear internal boundaries. Routers only parse and validate HTTP, check ownership and map errors. Business logic lives in services. Models and schemas are separate (SQLAlchemy vs Pydantic).

## Request lifecycle

1. The browser calls the API with `Authorization: Bearer <JWT>`. `deps.current_user` decodes it and loads the user, or returns 401.
2. Pydantic validates the body (lengths, enums, list sizes). The custom handler returns a readable 422 message.
3. The router calls a service. Slow or blocking work (PDF parsing, LLM, DNS, SMTP) runs in a threadpool.
4. Errors are mapped consistently: domain errors → 4xx with a human message; `OperationalError` → 503 "Database is unavailable"; other DB errors → 500 (logged).
5. An access-log middleware records method, path, status and latency.

## Data model

```mermaid
erDiagram
  users ||--|| candidate_profiles : has
  users ||--o{ match_results : gets
  users ||--o{ outreach : sends
  startups ||--o{ founders : has
  founders ||--o{ match_results : scored
  founders ||--o{ outreach : receives
  outreach ||--o{ outreach_events : logs

  users {
    int id PK
    string email UK
    string password_hash
    string full_name
  }
  candidate_profiles {
    int id PK
    int user_id FK,UK
    jsonb education
    jsonb experience
    jsonb skills
    jsonb projects
    jsonb interests
    jsonb target_roles
    jsonb preferred_industries
    jsonb preferred_locations
    text resume_text
  }
  startups {
    int id PK
    string slug UK
    string domain
    string industry
    string headquarters
    string funding_stage
    jsonb tags
    jsonb technologies
    jsonb source_urls
    string verification_status
    date last_verified
    string mx_status
    jsonb mx_records
  }
  founders {
    int id PK
    int startup_id FK
    string full_name
    string designation
    text background
    jsonb education
    jsonb previous_companies
    jsonb expertise
    string public_email
    string email_status
    jsonb source_urls
    string verification_status
  }
  match_results {
    int id PK
    int user_id FK
    int founder_id FK
    float score
    jsonb components
    jsonb reasons
    jsonb commonalities
    string semantic_method
  }
  outreach {
    int id PK
    int user_id FK
    int founder_id FK
    int startup_id FK
    string subject
    text body
    string status
    jsonb personalization
    jsonb facts_used
    string generation_method
    timestamptz approved_at
    timestamptz sent_at
    string sent_to
    text error_detail
  }
  outreach_events {
    int id PK
    int outreach_id FK
    string event_type
    string from_status
    string to_status
    text detail
  }
```

**Constraints and indexes:**

- unique `users.email`, `startups.slug`, `(founders.startup_id, full_name)`, `(match_results.user_id, founder_id)`, `(outreach.user_id, founder_id)` — the last is what prevents duplicate outreach
- indexes on foreign keys, `startups.industry/headquarters/funding_stage/domain`, `match_results.score`, `outreach.status`

**Why JSONB for profile sections:** they're always read and written as a whole document and validated by Pydantic on the way in. Five child tables would add joins with no query benefit.

## Pipelines

### Resume → profile

`PDF bytes` → validate (≤5 MB, `%PDF` magic, opens, not encrypted, ≤10 pages, has a text layer) → PyMuPDF text → **heuristic parser** (section headings, date ranges, degree and institution patterns, bullet grouping, taxonomy skill scan) → **optional LLM** (`format: json`, temperature 0, Pydantic-validated) → **grounding filter** (institutions, companies, projects and skills must appear in the text) → apply to the profile (replace name, links, education, experience, projects and skills when the new resume has them; keep target roles, industries, cities, headline and goal; return the previous profile for Undo) → matches marked stale.

### Matching

Load all founders with their startup → build one text document per founder → 3 candidate views (skills, experience, interests) → cosine similarity (embeddings or TF-IDF) → min-max to [0.1, 0.9] → per founder: skill, industry, role and experience components + commonality bonus → reasons → persist `match_results` (replacing the previous ones). Filters are applied at query time in SQL.

### Email generation

`build_fact_sheet` (candidate facts + founder and company facts + overlaps + commonalities + the target role that best fits this startup) → LLM draft → `validate_draft` (length, greeting, clichés, every proper noun and number grounded in the fact sheet) → one retry with the violations as feedback → otherwise `template_draft` → persist with method, warnings, personalisation notes and the fact sheet.

### Sending (test mode)

`approved` status required → `resolve_test_recipient` (configured, valid, **not** on any startup domain, **not** equal to any founder email) → build an RFC-822 message with a `[ReachPilot TEST]` prefix and an intended-founder banner → SMTP STARTTLS or `.eml` file → success: `sent_test`, timestamps, event; failure: `error_detail`, attempt count, event, status unchanged.

## Configuration and secrets

`app/core/config.py` (pydantic-settings) reads the environment and `.env`. Hosted Postgres URLs (`postgres://`) are normalised for psycopg3. No secret has a usable default, and `.env` files are git-ignored. The frontend only knows `NEXT_PUBLIC_API_URL`.

## Deployment topology (free tier)

Vercel (frontend) → Render web service (backend; runs `alembic upgrade head` and an idempotent seed on start) → Neon Postgres. No model on the hosted backend; it uses the deterministic fallbacks.
