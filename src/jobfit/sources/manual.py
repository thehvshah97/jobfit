"""Manual job description loader (local text/markdown file or public URL)."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

from jobfit.models import JobPosting
from jobfit.sources.base import html_to_text, make_job_id
from jobfit.sources.contacts import extract_contacts_from_jd, extract_poster_name


def load_manual_jd(
    source_input: str,
    title: str = "",
    company: str = "",
    location: str = "",
    apply_url: str = "",
    timeout: float = 20.0,
) -> JobPosting:
    """Load a JobPosting from a local file path or an http(s) URL."""
    is_url = source_input.startswith("http://") or source_input.startswith("https://")
    inferred_title = title
    inferred_company = company
    inferred_url = apply_url
    company_domain = ""

    if is_url:
        parsed = urlparse(source_input)
        company_domain = parsed.netloc.removeprefix("www.")
        inferred_url = inferred_url or source_input
        with httpx.Client(follow_redirects=True, timeout=timeout) as client:
            resp = client.get(
                source_input,
                headers={"User-Agent": "jobfit/0.1 (+https://github.com/)"},
            )
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")
            if not inferred_title and soup.title and soup.title.string:
                inferred_title = soup.title.string.strip()
            if not inferred_company:
                inferred_company = company_domain.split(".")[0].capitalize() if company_domain else "Unknown"
            description = html_to_text(resp.text)
    else:
        path = Path(source_input)
        if not path.exists():
            raise FileNotFoundError(f"JD file not found: {path}")
        description = path.read_text(encoding="utf-8").strip()
        lines = [ln.strip() for ln in description.splitlines() if ln.strip()]
        if not inferred_title and lines:
            inferred_title = lines[0][:80].lstrip("#").strip()
        if not inferred_company:
            inferred_company = "Unknown"

    contacts = extract_contacts_from_jd(description)
    poster_name = extract_poster_name(description)
    if contacts and not company_domain:
        company_domain = contacts[0].value.split("@", 1)[1]

    return JobPosting(
        id=make_job_id("manual", inferred_company, inferred_title, source_input),
        source="manual",
        title=inferred_title or "Role",
        company=inferred_company or "Unknown",
        location=location,
        url=source_input if is_url else "",
        apply_url=inferred_url,
        description=description,
        poster_name=poster_name,
        company_domain=company_domain,
        contacts=contacts,
    )
