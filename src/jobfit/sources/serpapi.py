"""SerpApi Google Jobs adapter (optional BYOK, supports India via gl='in')."""

from __future__ import annotations

import httpx

from jobfit.models import JobPosting
from jobfit.sources.base import make_job_id
from jobfit.sources.contacts import extract_contacts_from_jd, extract_poster_name

COUNTRY_NAME = {
    "in": "India",
    "us": "United States",
    "gb": "United Kingdom",
    "uk": "United Kingdom",
    "ca": "Canada",
    "de": "Germany",
    "sg": "Singapore",
}


def _date_chip(days: int) -> str | None:
    if days <= 0:
        return None
    if days <= 1:
        return "date_posted:today"
    if days <= 3:
        return "date_posted:3days"
    if days <= 7:
        return "date_posted:week"
    return "date_posted:month"


def search_serpapi(
    role: str,
    city: str,
    days: int,
    api_key: str,
    country: str = "in",
    timeout: float = 25.0,
) -> list[JobPosting]:
    cc = country.lower()
    country_label = COUNTRY_NAME.get(cc, country.upper())
    location_query = f"{city}, {country_label}" if city else country_label

    params: dict[str, str] = {
        "engine": "google_jobs",
        "q": f"{role} in {location_query}",
        "location": location_query,
        "gl": "gb" if cc == "uk" else cc,
        "hl": "en",
        "api_key": api_key,
    }
    chip = _date_chip(days)
    if chip:
        params["chips"] = chip

    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        resp = client.get("https://serpapi.com/search.json", params=params)
        resp.raise_for_status()
        payload = resp.json()

    results: list[JobPosting] = []
    for raw in payload.get("jobs_results", []):
        title = raw.get("title") or ""
        company = raw.get("company_name") or "Unknown"
        loc = raw.get("location") or ""
        description = raw.get("description") or ""
        apply_options = raw.get("apply_options") or []
        apply_url = apply_options[0].get("link", "") if apply_options else ""
        share_url = raw.get("share_link") or apply_url
        extensions = raw.get("detected_extensions") or {}
        salary = extensions.get("salary") or ""

        results.append(
            JobPosting(
                id=make_job_id("serpapi", company, title, str(raw.get("job_id", share_url))),
                source="serpapi",
                title=title,
                company=company,
                location=loc,
                url=share_url,
                apply_url=apply_url or share_url,
                posted_at=None,
                description=description,
                salary=salary,
                poster_name=extract_poster_name(description),
                contacts=extract_contacts_from_jd(description),
            )
        )
    return results
