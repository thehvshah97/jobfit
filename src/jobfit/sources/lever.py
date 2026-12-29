"""Public Lever postings JSON API adapter (no API key required)."""

from __future__ import annotations

from datetime import datetime, timezone

import httpx

from jobfit.models import CompanyTarget, JobPosting
from jobfit.sources.base import html_to_text, make_job_id, matches_location, matches_role, within_days
from jobfit.sources.contacts import extract_contacts_from_jd, extract_poster_name


def _parse_epoch_ms(value: int | float | None) -> datetime | None:
    if value is None:
        return None
    try:
        return datetime.fromtimestamp(float(value) / 1000.0, tz=timezone.utc)
    except (ValueError, OSError):
        return None


def fetch_lever(
    target: CompanyTarget,
    role: str,
    city: str,
    days: int,
    include_remote: bool = True,
    timeout: float = 20.0,
) -> list[JobPosting]:
    url = f"https://api.lever.co/v0/postings/{target.board}"
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        resp = client.get(url, params={"mode": "json"})
        resp.raise_for_status()
        items = resp.json()

    if not isinstance(items, list):
        return []

    results: list[JobPosting] = []
    for raw in items:
        title = raw.get("text") or ""
        categories = raw.get("categories") or {}
        loc = categories.get("location") or ""
        posted_at = _parse_epoch_ms(raw.get("createdAt"))
        if not within_days(posted_at, days):
            continue
        if not matches_location(loc, city, include_remote=include_remote):
            continue

        parts = [raw.get("descriptionPlain") or html_to_text(raw.get("description") or "")]
        for section in raw.get("lists") or []:
            heading = section.get("text") or ""
            body = html_to_text(section.get("content") or "")
            if heading or body:
                parts.append(f"{heading}\n{body}".strip())
        if raw.get("additionalPlain"):
            parts.append(raw["additionalPlain"])
        description = "\n\n".join(p for p in parts if p).strip()

        if not matches_role(title, description, role):
            continue
        apply_url = raw.get("applyUrl") or raw.get("hostedUrl") or ""
        hosted_url = raw.get("hostedUrl") or apply_url
        results.append(
            JobPosting(
                id=make_job_id("lever", target.name, title, str(raw.get("id", hosted_url))),
                source="lever",
                title=title,
                company=target.name,
                location=loc,
                url=hosted_url,
                apply_url=apply_url,
                posted_at=posted_at,
                description=description,
                poster_name=extract_poster_name(description),
                company_domain=target.domain,
                contacts=extract_contacts_from_jd(description),
            )
        )
    return results
