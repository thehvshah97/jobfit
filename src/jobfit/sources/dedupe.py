"""Deduplication across job boards, preferring direct ATS/company apply URLs."""

from __future__ import annotations

import re

from jobfit.models import JobPosting
from jobfit.sources.base import expand_city_aliases

SOURCE_PRIORITY = {
    "greenhouse": 5,
    "lever": 5,
    "ashby": 5,
    "manual": 5,
    "serpapi": 2,
    "adzuna": 1,
}


def _norm_company(company: str) -> str:
    c = (company or "").lower()
    c = re.sub(r"\b(inc|llc|ltd|limited|pvt|private|corp|corporation|technologies|tech)\b", "", c)
    return re.sub(r"[^a-z0-9]+", "", c)


def _norm_title(title: str) -> str:
    t = (title or "").lower()
    t = re.sub(r"\([^)]*\)", "", t)
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def _norm_city(location: str) -> str:
    loc = (location or "").lower()
    for city in ("bengaluru", "mumbai", "delhi", "hyderabad", "chennai", "pune", "kolkata", "remote"):
        if any(a in loc for a in expand_city_aliases(city)):
            return city
    return re.sub(r"[^a-z0-9]+", " ", loc).strip()[:24]


def _preference_score(job: JobPosting) -> tuple[int, int, int]:
    return (
        SOURCE_PRIORITY.get(job.source, 0),
        1 if job.apply_url else 0,
        len(job.description or ""),
    )


def dedupe_jobs(jobs: list[JobPosting]) -> list[JobPosting]:
    best: dict[tuple[str, str, str], JobPosting] = {}
    for job in jobs:
        key = (_norm_company(job.company), _norm_title(job.title), _norm_city(job.location))
        existing = best.get(key)
        if existing is None or _preference_score(job) > _preference_score(existing):
            if existing is not None:
                # Merge any verbatim contacts discovered on the duplicate entry
                seen_emails = {c.value.lower() for c in job.contacts}
                for contact in existing.contacts:
                    if contact.value.lower() not in seen_emails:
                        job.contacts.append(contact)
                if not job.posted_at and existing.posted_at:
                    job.posted_at = existing.posted_at
                if not job.salary and existing.salary:
                    job.salary = existing.salary
            best[key] = job
        else:
            seen_emails = {c.value.lower() for c in existing.contacts}
            for contact in job.contacts:
                if contact.value.lower() not in seen_emails:
                    existing.contacts.append(contact)
    return list(best.values())
