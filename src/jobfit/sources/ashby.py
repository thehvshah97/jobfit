"""Public Ashby posting API adapter (no API key required)."""

from __future__ import annotations

from datetime import datetime

import httpx

from jobfit.models import CompanyTarget, JobPosting
from jobfit.sources.base import html_to_text, make_job_id, matches_location, matches_role, within_days
from jobfit.sources.contacts import extract_contacts_from_jd, extract_poster_name


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def fetch_ashby(
    target: CompanyTarget,
    role: str,
    city: str,
    days: int,
    include_remote: bool = True,
    timeout: float = 20.0,
) -> list[JobPosting]:
    url = f"https://api.ashbyhq.com/posting-api/job-board/{target.board}"
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        resp = client.get(url, params={"includeCompensation": "true"})
        resp.raise_for_status()
        payload = resp.json()

    results: list[JobPosting] = []
    for raw in payload.get("jobs", []):
        title = raw.get("title") or ""
        loc = raw.get("location") or ""
        if raw.get("isRemote") and "remote" not in loc.lower():
            loc = f"{loc} (Remote)".strip()
        posted_at = _parse_iso(raw.get("publishedAt") or raw.get("updatedAt"))
        if not within_days(posted_at, days):
            continue
        if not matches_location(loc, city, include_remote=include_remote):
            continue
        description = raw.get("descriptionPlain") or html_to_text(raw.get("descriptionHtml") or "")
        if not matches_role(title, description, role):
            continue
        apply_url = raw.get("applyUrl") or raw.get("jobUrl") or ""
        job_url = raw.get("jobUrl") or apply_url
        comp = raw.get("compensation") or {}
        salary = comp.get("compensationTierSummary") or ""
        results.append(
            JobPosting(
                id=make_job_id("ashby", target.name, title, str(raw.get("id", job_url))),
                source="ashby",
                title=title,
                company=target.name,
                location=loc,
                url=job_url,
                apply_url=apply_url,
                posted_at=posted_at,
                description=description,
                salary=salary,
                poster_name=extract_poster_name(description),
                company_domain=target.domain,
                contacts=extract_contacts_from_jd(description),
            )
        )
    return results
