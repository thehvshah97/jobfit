"""Adzuna Jobs API adapter (supports India via country='in', free tier available)."""

from __future__ import annotations

from datetime import datetime

import httpx

from jobfit.models import JobPosting
from jobfit.sources.base import html_to_text, make_job_id
from jobfit.sources.contacts import extract_contacts_from_jd, extract_poster_name


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def search_adzuna(
    role: str,
    city: str,
    days: int,
    app_id: str,
    app_key: str,
    country: str = "in",
    results_per_page: int = 25,
    timeout: float = 20.0,
) -> list[JobPosting]:
    url = f"https://api.adzuna.com/v1/api/jobs/{country.lower()}/search/1"
    params: dict[str, str | int] = {
        "app_id": app_id,
        "app_key": app_key,
        "what": role,
        "results_per_page": min(max(results_per_page, 1), 50),
        "sort_by": "date",
    }
    if city:
        params["where"] = city
    if days > 0:
        params["max_days_old"] = days

    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        resp = client.get(url, params=params)
        resp.raise_for_status()
        payload = resp.json()

    results: list[JobPosting] = []
    for raw in payload.get("results", []):
        title = html_to_text(raw.get("title") or "")
        company = ((raw.get("company") or {}).get("display_name") or "").strip() or "Unknown"
        loc = ((raw.get("location") or {}).get("display_name") or "").strip()
        description = html_to_text(raw.get("description") or "")
        redirect_url = raw.get("redirect_url") or ""
        salary_min = raw.get("salary_min")
        salary_max = raw.get("salary_max")
        salary = ""
        if salary_min and salary_max:
            salary = f"{int(salary_min):,} - {int(salary_max):,}"
        elif salary_min:
            salary = f"{int(salary_min):,}+"

        results.append(
            JobPosting(
                id=make_job_id("adzuna", company, title, str(raw.get("id", redirect_url))),
                source="adzuna",
                title=title,
                company=company,
                location=loc,
                url=redirect_url,
                apply_url=redirect_url,
                posted_at=_parse_iso(raw.get("created")),
                description=description,
                salary=salary,
                poster_name=extract_poster_name(description),
                contacts=extract_contacts_from_jd(description),
            )
        )
    return results
