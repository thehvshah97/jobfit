"""Typer CLI for jobfit."""

from __future__ import annotations

import shutil
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from jobfit.config import load_settings
from jobfit.engine.jd_parser import parse_jd
from jobfit.engine.llm import LLMClient
from jobfit.engine.selector import quick_score_job, select_items
from jobfit.engine.verifier import verify_bundle
from jobfit.engine.writer import draft_cold_email, draft_cover_letter
from jobfit.enrichment.hunter import find_email_hunter
from jobfit.io_utils import load_companies, load_jobs, load_profile, make_application_dir, save_jobs
from jobfit.models import JobPosting, TailoredBundle
from jobfit.render.markdown_html import write_application_files
from jobfit.render.typst_render import render_cover_letter_pdf, render_resume_pdf_autofit
from jobfit.sources.adzuna import search_adzuna
from jobfit.sources.ashby import fetch_ashby
from jobfit.sources.dedupe import dedupe_jobs
from jobfit.sources.greenhouse import fetch_greenhouse
from jobfit.sources.lever import fetch_lever
from jobfit.sources.manual import load_manual_jd
from jobfit.sources.serpapi import search_serpapi

app = typer.Typer(
    name="jobfit",
    help="Local-first, zero-hallucination job discovery, resume tailoring, cover letter, and cold outreach CLI.",
    no_args_is_help=True,
)
console = Console()


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


@app.command()
def init(
    directory: Path = typer.Option(Path("."), "--dir", help="Target directory for starter files."),
) -> None:
    """Copy starter experience.yaml, companies.yaml, and .env.example into a directory."""
    directory.mkdir(parents=True, exist_ok=True)
    root = _repo_root()
    copies = [
        (root / "examples" / "experience.yaml", directory / "experience.yaml"),
        (root / "examples" / "companies.yaml", directory / "companies.yaml"),
        (root / ".env.example", directory / ".env.example"),
    ]
    for src, dst in copies:
        if not src.exists():
            continue
        if dst.exists():
            console.print(f"[yellow]Skipped (already exists):[/yellow] {dst}")
            continue
        shutil.copy2(src, dst)
        console.print(f"[green]Created:[/green] {dst}")
    console.print("\nNext: edit [bold]experience.yaml[/bold] and run [bold]jobfit validate experience.yaml[/bold].")


@app.command()
def validate(
    profile_path: Path = typer.Argument(..., help="Path to your master experience.yaml"),
) -> None:
    """Validate master experience.yaml schema and check all IDs are globally unique."""
    profile = load_profile(profile_path)
    total_exp_bullets = sum(len(e.bullets) for e in profile.experience)
    total_proj_bullets = sum(len(p.bullets) for p in profile.projects)
    console.print(
        f"[green]Valid![/green] {profile.basics.name} — "
        f"{len(profile.skills)} skills, {len(profile.experience)} roles ({total_exp_bullets} bullets), "
        f"{len(profile.projects)} projects ({total_proj_bullets} bullets), {len(profile.education)} education entries."
    )


@app.command()
def search(
    role: str = typer.Option(..., "--role", "-r", help="Role to search, e.g. 'Backend Engineer'"),
    city: str = typer.Option("", "--city", "-c", help="City filter, e.g. 'Bengaluru'"),
    days: int = typer.Option(7, "--days", "-d", help="Only jobs posted in the last N days"),
    country: str = typer.Option("", "--country", help="2-letter country code (defaults to 'in')"),
    companies_path: Path = typer.Option(Path("companies.yaml"), "--companies", help="ATS watchlist YAML"),
    profile_path: Path | None = typer.Option(None, "--profile", "-p", help="Optional experience.yaml for pre-ranking"),
    include_remote: bool = typer.Option(True, "--include-remote/--no-remote", help="Include remote roles in ATS results"),
    out: Path = typer.Option(Path("jobs.json"), "--out", "-o", help="Output JSON file for matched jobs"),
    sources: str = typer.Option("ats,adzuna,serpapi", "--sources", help="Comma-separated: ats,greenhouse,lever,ashby,adzuna,serpapi"),
) -> None:
    """Search configured job boards for a role in a city posted within the last N days."""
    settings = load_settings()
    cc = (country or settings.default_country or "in").lower()
    enabled = {s.strip().lower() for s in sources.split(",") if s.strip()}
    if "ats" in enabled:
        enabled.update({"greenhouse", "lever", "ashby"})

    collected: list[JobPosting] = []

    # 1. Direct public ATS boards from companies.yaml (free, no API key)
    if companies_path.exists() and (enabled & {"greenhouse", "lever", "ashby"}):
        cfg = load_companies(companies_path)
        for target in cfg.companies:
            if target.ats not in enabled:
                continue
            try:
                if target.ats == "greenhouse":
                    hits = fetch_greenhouse(target, role, city, days, include_remote=include_remote)
                elif target.ats == "lever":
                    hits = fetch_lever(target, role, city, days, include_remote=include_remote)
                else:
                    hits = fetch_ashby(target, role, city, days, include_remote=include_remote)
                console.print(f"[dim]{target.name} ({target.ats}): {len(hits)} match(es)[/dim]")
                collected.extend(hits)
            except Exception as exc:
                console.print(f"[yellow]Warn:[/yellow] {target.name} ({target.ats}) failed: {exc}")

    # 2. Adzuna API (supports India via country='in')
    if "adzuna" in enabled:
        if settings.adzuna_app_id and settings.adzuna_app_key:
            try:
                hits = search_adzuna(
                    role,
                    city,
                    days,
                    app_id=settings.adzuna_app_id,
                    app_key=settings.adzuna_app_key,
                    country=cc,
                )
                console.print(f"[dim]adzuna ({cc}): {len(hits)} match(es)[/dim]")
                collected.extend(hits)
            except Exception as exc:
                console.print(f"[yellow]Warn:[/yellow] adzuna failed: {exc}")
        else:
            console.print("[dim]adzuna skipped (ADZUNA_APP_ID / ADZUNA_APP_KEY not set)[/dim]")

    # 3. SerpApi Google Jobs (optional BYOK)
    if "serpapi" in enabled:
        if settings.serpapi_api_key:
            try:
                hits = search_serpapi(role, city, days, api_key=settings.serpapi_api_key, country=cc)
                console.print(f"[dim]serpapi ({cc}): {len(hits)} match(es)[/dim]")
                collected.extend(hits)
            except Exception as exc:
                console.print(f"[yellow]Warn:[/yellow] serpapi failed: {exc}")
        else:
            console.print("[dim]serpapi skipped (SERPAPI_API_KEY not set)[/dim]")

    deduped = dedupe_jobs(collected)

    if profile_path and profile_path.exists():
        profile = load_profile(profile_path)
        for job in deduped:
            job.pre_score = quick_score_job(profile, job)
        deduped.sort(key=lambda j: j.pre_score or 0.0, reverse=True)

    save_jobs(deduped, out)

    if not deduped:
        console.print(f"\n[yellow]No matching jobs found.[/yellow] Saved empty list to {out}.")
        return

    table = Table(title=f"{len(deduped)} Job(s) — '{role}' in '{city or cc.upper()}' (past {days}d)")
    table.add_column("ID", style="cyan", no_wrap=True)
    table.add_column("Fit%", justify="right", no_wrap=True)
    table.add_column("Company", style="bold", max_width=14, overflow="ellipsis")
    table.add_column("Title", max_width=32, overflow="ellipsis")
    table.add_column("Location", max_width=22, overflow="ellipsis")
    table.add_column("Source", no_wrap=True)
    for job in deduped[:25]:
        fit = f"{job.pre_score:.0f}%" if job.pre_score is not None else "-"
        loc_short = (job.location[:19] + "...") if len(job.location) > 22 else (job.location or "-")
        table.add_row(
            job.id,
            fit,
            job.company,
            job.title,
            loc_short,
            job.source,
        )
    console.print(table)
    console.print(
        f"\nSaved full details & direct apply URLs to [bold]{out}[/bold]. "
        f"Tailor any job with: [bold]jobfit tailor <job_id> --jobs {out} --profile experience.yaml[/bold]"
    )


@app.command()
def rank(
    jobs_path: Path = typer.Option(Path("jobs.json"), "--jobs", help="Path to jobs.json"),
    profile_path: Path = typer.Option(Path("experience.yaml"), "--profile", "-p", help="Path to experience.yaml"),
) -> None:
    """Cheaply pre-rank jobs.json against your master experience.yaml."""
    jobs = load_jobs(jobs_path)
    profile = load_profile(profile_path)
    for job in jobs:
        job.pre_score = quick_score_job(profile, job)
    jobs.sort(key=lambda j: j.pre_score or 0.0, reverse=True)
    save_jobs(jobs, jobs_path)

    table = Table(title=f"Ranked {len(jobs)} Job(s)")
    table.add_column("ID", style="cyan", no_wrap=True)
    table.add_column("Fit%", justify="right")
    table.add_column("Company", style="bold")
    table.add_column("Title")
    table.add_column("Contacts")
    for job in jobs[:25]:
        emails = ", ".join(c.value for c in job.contacts if c.kind == "email") or "-"
        table.add_row(job.id, f"{job.pre_score:.0f}%", job.company, job.title, emails)
    console.print(table)


@app.command()
def tailor(
    target: str = typer.Argument(..., help="JD file path, public URL, or job ID from --jobs"),
    profile_path: Path = typer.Option(Path("experience.yaml"), "--profile", "-p", help="Path to experience.yaml"),
    jobs_path: Path | None = typer.Option(None, "--jobs", help="jobs.json when passing a job ID"),
    title: str = typer.Option("", "--title", help="Override role title (for manual JD files)"),
    company: str = typer.Option("", "--company", help="Override company name (for manual JD files)"),
    location: str = typer.Option("", "--location", help="Override location (for manual JD files)"),
    apply_url: str = typer.Option("", "--apply-url", help="Override apply URL (for manual JD files)"),
    provider: str = typer.Option("", "--provider", help="local | gemini | openai | anthropic | ollama"),
    model: str = typer.Option("", "--model", help="Optional LLM model override"),
    out_root: Path = typer.Option(Path("applications"), "--out", "-o", help="Root folder for generated bundles"),
    max_projects: int = typer.Option(3, "--max-projects", help="Max projects to include in resume"),
    max_bullets_per_exp: int = typer.Option(4, "--max-exp-bullets", help="Max bullets per role"),
) -> None:
    """Tailor a zero-hallucination resume, cover letter, cold email, and gap report for a job."""
    settings = load_settings()
    profile = load_profile(profile_path)

    job: JobPosting | None = None
    if jobs_path and jobs_path.exists():
        for candidate in load_jobs(jobs_path):
            if candidate.id == target:
                job = candidate
                break

    if job is None:
        job = load_manual_jd(
            target,
            title=title,
            company=company,
            location=location,
            apply_url=apply_url,
        )
    else:
        if title:
            job.title = title
        if company:
            job.company = company
        if location:
            job.location = location
        if apply_url:
            job.apply_url = apply_url

    llm = LLMClient(settings, provider=provider or None, model=model or None)
    parsed_jd = parse_jd(job, profile=profile, llm=llm)
    selection = select_items(
        profile,
        job,
        parsed_jd,
        llm=llm,
        max_bullets_per_exp=max_bullets_per_exp,
        max_projects=max_projects,
    )
    cover_letter = draft_cover_letter(profile, job, parsed_jd, selection, llm=llm)
    cold_email = draft_cold_email(profile, job, parsed_jd, selection, llm=llm)
    verification = verify_bundle(profile, parsed_jd, selection, cover_letter, cold_email)

    bundle = TailoredBundle(
        job=job,
        parsed_jd=parsed_jd,
        selection=selection,
        cover_letter=cover_letter,
        cold_email=cold_email,
        verification=verification,
    )

    out_dir = make_application_dir(out_root, job.company, job.title)
    paths = write_application_files(profile, bundle, out_dir)

    templates_dir = _repo_root() / "templates"
    resume_pdf, pages, pdf_msg = render_resume_pdf_autofit(
        templates_dir / "resume.typ",
        paths["resume_data"],
        out_dir / "resume.pdf",
        max_pages=1,
    )
    cover_pdf, cl_msg = render_cover_letter_pdf(
        templates_dir / "cover_letter.typ",
        paths["cover_letter_data"],
        out_dir / "cover_letter.pdf",
    )

    status = "[green]PASSED[/green]" if verification.passed else "[yellow]REVIEW NEEDED[/yellow]"
    console.print(f"\n[bold]Tailored:[/bold] {job.title} @ {job.company}")
    console.print(f"[bold]Apply URL:[/bold] {job.best_apply_url or 'N/A (manual JD)'}")
    console.print(f"[bold]Provider:[/bold] {selection.provider} | [bold]Verification:[/bold] {status}")
    console.print(f"[bold]Matched:[/bold] {len(selection.matched_requirements)} | [bold]Honest gaps omitted:[/bold] {len(selection.gaps)}")
    if job.contacts:
        console.print("[bold]Verbatim contact(s):[/bold] " + ", ".join(f"{c.value} ({c.source})" for c in job.contacts))
    if job.poster_name:
        console.print(f"[bold]Poster named in JD:[/bold] {job.poster_name}")
    if resume_pdf:
        console.print(f"[green]Resume PDF:[/green] {resume_pdf} — {pdf_msg}")
    else:
        console.print(f"[dim]Resume PDF skipped: {pdf_msg}[/dim]")
    if cover_pdf:
        console.print(f"[green]Cover Letter PDF:[/green] {cover_pdf}")
    else:
        console.print(f"[dim]Cover Letter PDF skipped: {cl_msg}[/dim]")
    console.print(f"\n[green]Bundle written to:[/green] {out_dir}")


@app.command()
def enrich(
    name: str = typer.Option(..., "--name", "-n", help="Full name of recruiter or hiring manager"),
    domain: str = typer.Option(..., "--domain", "-d", help="Company domain, e.g. razorpay.com"),
) -> None:
    """Look up a work email via Hunter.io (BYOK, optional). Never guesses patterns."""
    settings = load_settings()
    if not settings.hunter_api_key:
        console.print("[yellow]HUNTER_API_KEY is not set.[/yellow] Add it to your .env to enable email lookup.")
        raise typer.Exit(code=1)
    contact = find_email_hunter(name, domain, api_key=settings.hunter_api_key)
    if contact.status == "not_found":
        console.print(f"[yellow]Not found:[/yellow] {contact.note}")
        return
    console.print(
        f"[bold]Email:[/bold] {contact.value}\n"
        f"[bold]Status:[/bold] {contact.status} (confidence: {contact.confidence})\n"
        f"[bold]Source:[/bold] {contact.source} — {contact.note}"
    )


if __name__ == "__main__":
    app()
