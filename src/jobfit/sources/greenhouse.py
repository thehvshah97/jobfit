"""Public Greenhouse job board JSON API adapter (no API key required)."""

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


def fetch_greenhouse(
    target: CompanyTarget,
    role: str,
    city: str,
    days: int,
    include_remote: bool = True,
    timeout: float = 20.0,
) -> list[JobPosting]:
    url = f"https://boards-api.greenhouse.io/v1/boards/{target.board}/jobs"
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        resp = client.get(url, params={"content": "true"})
        resp.raise_for_status()
        payload = resp.json()

    results: list[JobPosting] = []
    for raw in payload.get("jobs", []):
        title = raw.get("title") or ""
        loc = (raw.get("location") or {}).get("name") or ""
        posted_at = _parse_iso(raw.get("updated_at") or raw.get("first_published"))
        if not within_days(posted_at, days):
            continue
        if not matches_location(loc, city, include_remote=include_remote):
            continue
        description = html_to_text(raw.get("content") or "")
        if not matches_role(title, description, role):
            continue
        apply_url = raw.get("absolute_url") or ""
        results.append(
            JobPosting(
                id=make_job_id("greenhouse", target.name, title, str(raw.get("id", apply_url))),
                source="greenhouse",
                title=title,
                company=target.name,
                location=loc,
                url=apply_url,
                apply_url=apply_url,
                posted_at=posted_at,
                description=description,
                poster_name=extract_poster_name(description),
                company_domain=target.domain,
                contacts=extract_contacts_from_jd(description),
            )
        )
    return results
