# Submission kit

## "Your database and founder-email approach" (short note for the Tally form)

> **Database:** 33 Indian startups and 74 founders that I would want to work at as an engineer: AI/ML (Sarvam, Composio, TrueFoundry…), developer tools (Postman, Hasura, SigNoz…), fintech (Razorpay, Juspay, Zerodha…), SaaS, HealthTech, EdTech, deep tech and consumer. Every record cites public sources (227 citations: company pages, YC, YourStory, Inc42, TechCrunch and others) and carries a verification status and date. 20 founders are marked "partially verified" where sources disagreed. Nothing was scraped against site terms, and no founder email was guessed or stored.
>
> **Finding emails:** (1) take the mail domain from the company site; (2) live DNS MX check, which is implemented: all 33 domains accept mail, 28 on Google Workspace and 5 on Microsoft 365; (3) harvest publicly listed addresses first (company and personal sites, press, talks), keeping the source URL; (4) generate candidates from the 8 common patterns, ranked by a prior, and learn the company's pattern from any one known address; (5) verify with SMTP RCPT probes from a port-25 VPS, detecting catch-all domains with a random-address probe and marking those "risky"; (6) use a paid verifier or finder API only for the unresolved ~25%. Only "verified" or "public" addresses are ever sendable.
>
> **Cost per 1,000 founders:** about $5–6 fully self-hosted (one small VPS; DNS is free), about $15–30 with a commercial verifier and finder fallback for catch-all and Microsoft 365 domains, and about $30–100 if fully outsourced. Expected yield is 65–90% verified, depending on the tier.

## Final checklist

| Required | Status | Where |
|---|---|---|
| Working tool: background → ranked people → profile → personalised email → review/edit → test send → tracking | ✅ Built, tested end to end in a browser and with 41 API tests | app |
| Own database of Indian startups, self-sourced | ✅ 33 startups / 74 founders with citations | `data/` |
| How to find and verify founder emails, cost per 1,000 | ✅ Implemented MX + patterns; designed SMTP and vendor tiers; cost table | `docs/methodology.md` §3 |
| Open-source models / free tools only, no API keys needed | ✅ Free tiers: Gemini (primary) → Groq `gpt-oss-120b` (fallback) → Ollama; the app runs with **no** keys via templates + TF-IDF | `app/services/llm.py` |
| No keys or secrets in the repo | ✅ `.env` git-ignored; `.env.example` only | `.gitignore` |
| Don't email real founders | ✅ Server-enforced `TEST_RECIPIENT`; founder domains blocked | `email_sender.py` |
| Methodology Google Doc with the 9 headings in order, open to anyone with the link | ⏳ Content ready in `docs/methodology.md` → **you**: paste into a Google Doc and set sharing to "Anyone with the link" | — |
| GitHub repository with README | ⏳ Local repo ready with commits → **you**: create a GitHub repo and push | — |
| Hosted link *or* GitHub with clear setup steps | ⏳ README has setup steps; hosting needs your Neon, Render and Vercel accounts | README → Deployment |
| About you, hours spent, portfolio | ⏳ **you** | Tally form |

## Turning the methodology into a Google Doc

1. Open Google Docs → Blank document.
2. Tools → Preferences → turn on **"Enable Markdown"**.
3. Copy the contents of `docs/methodology.md` → right-click → **Paste from Markdown**. Headings, tables and code blocks convert.
4. Share → General access → **Anyone with the link · Viewer**. Copy the link into the form.
