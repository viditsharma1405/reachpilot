# Submission kit

## "Your database and founder-email approach" (short note for the Tally form)

> **Database:** 57 Indian startups (7 cities) and 132 founders I'd want to work at, across AI/ML (Sarvam, Composio, TrueFoundry), dev tools (Postman, Hasura, SigNoz), fintech (Razorpay, Juspay, Zerodha), SaaS, health, edtech and space. Every record cites public sources (394 citations) with a verification status and date; 49 founders are marked "partially verified" where sources disagreed. Nothing was scraped against site terms and no email was guessed or stored.
>
> **Finding emails, run on the real sample:**
> 1. A live MX check: all 57 domains accept mail (46 Google Workspace, 8 Microsoft 365, 3 others).
> 2. A search for publicly listed founder addresses: none published, which is the normal case.
> 3. Company email-format evidence from public format data for 9 companies. It showed the usual `first@` guess is wrong for Razorpay, Zerodha, Postman and Hasura (`first.last@`), so guesses are now ranked per company.
> 4. An SMTP RCPT verifier with catch-all detection, built and tested but switched off. Port 25 is blocked on normal networks (I measured it timing out), so it needs a small VPS.
>
> Only public or verified addresses would ever be sendable.
>
> **Cost per 1,000 founders:** about $5–6 self-hosted (one VPS; DNS is free), $15–30 with a paid verifier for catch-all and Microsoft 365 domains, $30–100 fully outsourced.

## Final checklist

| Required | Status |
|---|---|
| Working tool: background → ranked people → profile → personal email → review/edit → test send → tracking | ✅ 62 API tests + browser-tested |
| Own database of Indian startups, self-sourced | ✅ 57 / 132 / 394 citations |
| Find and verify founder emails + cost per 1,000 | ✅ Real-sample results + verifier + cost table (methodology §3) |
| Free tools; runs with no API keys | ✅ Gemini/Groq optional; template + TF-IDF fallback |
| No secrets in repo | ✅ `.env` ignored; history clean |
| No emails to real founders | ✅ Server-enforced test recipient |
| Methodology Google Doc (9 headings, in order, anyone with link) | ⏳ Paste `docs/methodology.md` (see below) |
| GitHub repo with README + screenshots | ⏳ Set your git identity, rewrite authors, push |
| Hosted link | ✅ https://reachpilot-gamma.vercel.app (Vercel) · API on Render · Postgres on Neon |

## Before you submit (only you can do these)

1. **Use Mapped yourself** (10 minutes): sign up, upload a resume, click through. Add one or two sentences of your own to §1 of the doc, e.g. what surprised you.
2. **Read the doc once aloud** and change anything that doesn't sound like you. The walkthrough will ask about it.
3. **Rehearse 4 answers** (2 minutes each):
   - how a score is computed (show the breakdown in Discover)
   - how the fact check works (show the fact sheet + a repaired draft)
   - how the Gemini → Groq → template fallback works
   - why test sends can't reach founders (`email_sender.resolve_test_recipient`)
4. ✅ Hosted link and GitHub link are in the methodology header (re-check them in the Google Doc copy).

## Google Doc

Google Docs → Tools → Preferences → **Enable Markdown** → paste `docs/methodology.md` with **Paste from Markdown** → Share → **Anyone with the link · Viewer**.
