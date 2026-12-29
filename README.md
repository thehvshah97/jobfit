# jobfit

Local-first, **zero-hallucination** job discovery, resume tailoring, cover letter, and cold outreach CLI.

You maintain **one master experience bank** (`experience.yaml`) with all your roles, bullet points, projects, and skills. For every job description, `jobfit` **selects and ranks only your real items by ID**, writes a grounded cover letter and short cold email draft, reports **honest skill gaps** instead of inventing experience, and outputs clean application artifacts plus the direct apply link.

## Why this approach?

- **Zero hallucination by construction:** Resume content comes strictly from validated IDs in `experience.yaml`. Unknown IDs returned by an LLM are stripped automatically.
- **Verification pass:** Flags unverified numbers/metrics or missing gap skills falsely claimed in generated cover letters or cold emails.
- **Honest gap report:** Shows exactly what the JD asked for that isn't in your bank—so you know what's omitted and why.
- **Local-first & BYOK:** Works completely offline with `--provider local` (deterministic matcher, zero API keys), or plug in Gemini, OpenAI, Anthropic, or local Ollama.
- **India-ready job discovery:** Default country is `in`, with smart Indian city aliases (`Bengaluru` ↔ `Bangalore` ↔ `BLR`, `Gurugram` ↔ `Gurgaon`, `Delhi NCR` ↔ `Noida`, `Mumbai` ↔ `Bombay`, etc.).
- **No guessed cold emails:** Extracts emails *verbatim* from job descriptions (tagged with source) and supports optional BYOK lookup via Hunter.io (`jobfit enrich`) when you supply a recruiter name + domain.

## Quick start (60 seconds)

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Try the sample profile and sample JD immediately (no API keys needed!)
jobfit validate examples/experience.yaml
jobfit tailor examples/sample_jd.txt \
  --profile examples/experience.yaml \
  --company KaveriPay \
  --title "Senior Backend Engineer" \
  --location "Bengaluru, India" \
  --out applications/
```

Optional PDF compilation (with automatic 1-page resume auto-fit):

```bash
brew install typst   # macOS
```

If `typst` is not installed, `jobfit` still generates print-ready `resume.html`, `resume.md`, `cover_letter.html`, `cover_letter.md`, `cold_email.md`, `gap_report.md`, and `bundle.json`.

## Setup for your own profile

```bash
jobfit init
cp .env.example .env
# Edit experience.yaml with your real roles, bullets, and projects
jobfit validate experience.yaml
```

## Job search (`role + city + past N days`)

```bash
# Search free public ATS feeds (companies.yaml) + optional Adzuna/SerpApi if keys are set
jobfit search \
  --role "Backend Engineer" \
  --city Bengaluru \
  --days 7 \
  --country in \
  --profile experience.yaml \
  --out jobs.json

# Tailor a specific match from jobs.json
jobfit tailor <job_id> --jobs jobs.json --profile experience.yaml
```

### Supported job sources

| Source | Key required? | Notes |
| --- | --- | --- |
| `manual` | No | Local `.txt`/`.md` file or public URL |
| `greenhouse` / `lever` / `ashby` | No | Official public JSON APIs for companies in `companies.yaml`, direct apply links |
| `adzuna` | Free API key | Native `country=in`, city filter, and `max_days_old` |
| `serpapi` | Optional BYOK | Google Jobs (`gl=in`) across broader boards with date filters |

Direct scraping of login-walled/anti-bot boards (e.g. LinkedIn, Indeed, Glassdoor) is intentionally excluded from default adapters.

## Using an LLM provider (optional)

Set in `.env` (or pass `--provider` on `jobfit tailor`):

- `local` (default) — deterministic offline scoring and grounded templates
- `gemini` — requires `GEMINI_API_KEY`
- `openai` — requires `OPENAI_API_KEY`
- `anthropic` — requires `ANTHROPIC_API_KEY`
- `ollama` — uses local Ollama server (`OLLAMA_BASE_URL`)

## Cold email lookup (optional, never guesses)

```bash
# Only when you already have a poster/recruiter name + company domain and HUNTER_API_KEY in .env
jobfit enrich --name "Priya Nair" --domain kaveripay.in
```

## Output bundle per job

Each run creates `applications/<YYYY-MM-DD>-<company>-<role>/`:

- `resume.md`, `resume.html`, and `resume.pdf` (if `typst` is installed, auto-fit to 1 page)
- `cover_letter.md`, `cover_letter.html`, and `cover_letter.pdf`
- `cold_email.md` — short grounded email/DM draft with recipient provenance
- `gap_report.md` — matched requirements (with source IDs), honest gaps, apply link, and verification result
- `bundle.json`, `resume_data.json`, `cover_letter_data.json` — structured outputs ready for a future local web UI or MCP server

## Run tests

```bash
pytest
```

## Roadmap

- Phase 2: Thin `localhost` web dashboard (FastAPI + browser preview of PDFs, gap reports, and application tracker)
- Phase 3: Optional MCP server wrapper exposing `jobfit` tools directly to AI coding/desktop agents
- Additional country/board adapters behind the same interface
