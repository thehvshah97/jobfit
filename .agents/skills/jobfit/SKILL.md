---
name: jobfit
description: >-
  Runs zero-hallucination job discovery, resume tailoring, grounded cover letter
  and cold outreach drafting, gap reporting, and profile management using the
  jobfit CLI. Use when asked to initialize or update experience.yaml, search
  jobs for a role and city, rank matches, tailor a resume/cover letter/cold
  email for a job description, or verify an application bundle.
---

# jobfit (CLI Workflow)

Tailors job applications strictly from the user's real `experience.yaml` using the `jobfit` CLI, preventing hallucinated skills, metrics, projects, or recruiter emails.

## Prerequisites & Local Files

- Prefer the repo virtualenv if present (`.venv/bin/jobfit`), otherwise `jobfit`.
- Personal files stay at the repo root and must remain gitignored:
  - `experience.yaml` — master ground-truth experience bank (never fabricate or commit).
  - `companies.yaml` — public ATS watchlist (`greenhouse`, `lever`, `ashby`).
  - `.env` — optional API keys (`ADZUNA_*`, `SERPAPI_API_KEY`, `HUNTER_API_KEY`, LLM keys).
  - `jobs.json` and `applications/` — search results and generated bundles.
- See [experience-schema.md](./references/experience-schema.md) when creating or editing `experience.yaml`.

## Procedure

1. **Initialize or update `experience.yaml`**
   - If missing, run `jobfit init` or build `experience.yaml` directly from user-supplied sources (resume PDF/text, portfolio, project READMEs).
   - Copy facts, dates, metrics, and URLs verbatim; never invent unverified skills or metrics.
   - Ensure every ID across summaries, skills, experience, bullets, projects, education, and achievements is globally unique.
   - Validate immediately:
     ```bash
     jobfit validate experience.yaml
     ```

2. **Search and triage jobs**
   - Run search for the target role, city/region, and recency window (default country `in`; add `--sources ats` when no aggregator keys are configured):
     ```bash
     jobfit search --role "<Role>" --city "<City>" --days 7 --country in \
       --companies companies.yaml --profile experience.yaml --out jobs.json
     ```
   - To re-score an existing `jobs.json` after editing `experience.yaml`, run `jobfit rank jobs.json --profile experience.yaml`.
   - Inspect `jobs.json` directly before recommending roles:
     - Filter out non-matching titles (e.g., recruiting roles matching keywords in descriptions).
     - Check actual `location` values for country compatibility when remote roles are included.
     - Always surface the direct apply URL (`apply_url` or `url`) and job `id`.

3. **Tailor and verify an application bundle**
   - For a searched job ID:
     ```bash
     jobfit tailor <job_id> --jobs jobs.json --profile experience.yaml --out applications/
     ```
   - For a manual JD file or public URL:
     ```bash
     jobfit tailor path/to/jd.txt --profile experience.yaml \
       --company "<Company>" --title "<Title>" --location "<Location>" --out applications/
     ```
   - Use `--provider local` (default, zero API keys) for deterministic ID selection and verification, or a configured BYOK provider (`gemini`, `openai`, `anthropic`, `ollama`).
   - Review the generated bundle (`resume.md`, `cover_letter.md`, `cold_email.md`, `gap_report.md`, `bundle.json`). If rewriting prose in-agent for tone/clarity, cite **only** facts present in `experience.yaml` and the JD, and re-check that no gap skill or unverified number was introduced.
   - PDF output (`resume.pdf`, `cover_letter.pdf`) runs automatically if `typst` is installed (`brew install typst`); otherwise deliver the Markdown/HTML files cleanly.

4. **Handle recruiter / cold outreach contacts**
   - Only use emails extracted verbatim from the JD (`source: jd_text`) or explicitly supplied by the user.
   - Only when the user provides a recruiter's full name and company domain *and* `HUNTER_API_KEY` is configured, optionally run:
     ```bash
     jobfit enrich --name "<Full Name>" --domain "<company.com>"
     ```
   - Keep outreach draft-only — never auto-send emails or guess `first.last@company.com` patterns.

5. **Verify before handoff**
   - Confirm `jobfit validate` passed (after any profile edit).
   - Confirm `Verification: PASSED` in the bundle's `gap_report.md` (zero unknown IDs, zero unverified numbers, zero gap skills claimed).
   - Present: direct apply URL, selected projects/roles rationale, honest skill gaps omitted, verified contact(s) if any, and output bundle path.

## Guardrails

- **Zero hallucination:** Resume bullets come strictly from validated IDs in `experience.yaml`. Report missing JD requirements in `Honest Gaps` instead of implying proficiency.
- **No scraping gated boards:** Do not attempt to bypass logins, bot checks, or CAPTCHAs on sites like LinkedIn, Glassdoor, or Indeed; ask the user to paste the JD text instead.
- **Privacy & repo hygiene:** Never commit `experience.yaml`, `companies.yaml`, `jobs.json`, `applications/`, or `.env`, and never read or expose unrelated credential files.
