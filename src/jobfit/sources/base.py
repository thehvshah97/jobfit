"""Shared job source helpers, India-aware city aliases, and filtering."""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timedelta, timezone
from typing import Protocol

from bs4 import BeautifulSoup

from jobfit.models import JobPosting


CITY_ALIAS_GROUPS: list[set[str]] = [
    {"bengaluru", "bangalore", "blr"},
    {"mumbai", "bombay", "navi mumbai", "thane"},
    {"gurugram", "gurgaon"},
    {"delhi", "new delhi", "ncr", "delhi ncr", "noida", "greater noida", "gurugram", "gurgaon"},
    {"hyderabad", "hyd", "secunderabad"},
    {"chennai", "madras"},
    {"kolkata", "calcutta"},
    {"pune", "pimpri"},
    {"kochi", "cochin", "ernakulam"},
    {"thiruvananthapuram", "trivandrum"},
    {"ahmedabad", "gandhinagar"},
    {"remote", "anywhere", "work from home", "wfh"},
]


class JobSource(Protocol):
    name: str

    def search(self, role: str, city: str, days: int, country: str = "in") -> list[JobPosting]:
        ...


def make_job_id(source: str, company: str, title: str, external_id: str) -> str:
    raw = f"{source}:{company}:{title}:{external_id}".lower().encode("utf-8")
    digest = hashlib.sha1(raw).hexdigest()[:10]
    slug = re.sub(r"[^a-z0-9]+", "-", f"{company}-{title}".lower()).strip("-")[:32]
    return f"{slug}-{digest}"


def html_to_text(raw: str) -> str:
    if not raw:
        return ""
    if "<" not in raw and ">" not in raw:
        return raw.strip()
    soup = BeautifulSoup(raw, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    text = soup.get_text(separator="\n")
    lines = [line.strip() for line in text.splitlines()]
    cleaned = "\n".join(line for line in lines if line)
    return cleaned


def expand_city_aliases(city: str) -> set[str]:
    norm = city.strip().lower()
    if not norm:
        return set()
    aliases = {norm}
    for group in CITY_ALIAS_GROUPS:
        if norm in group:
            aliases.update(group)
    return aliases


def matches_location(job_location: str, city: str, include_remote: bool = True) -> bool:
    if not city.strip():
        return True
    loc = (job_location or "").lower()
    if not loc:
        return False
    aliases = expand_city_aliases(city)
    if include_remote:
        aliases.update({"remote"})
    return any(re.search(rf"\b{re.escape(alias)}\b", loc) for alias in aliases)


def matches_role(title: str, description: str, role: str) -> bool:
    if not role.strip():
        return True
    tokens = [t for t in re.split(r"[^a-z0-9+#.]+", role.lower()) if len(t) >= 2]
    if not tokens:
        return True
    title_low = (title or "").lower()
    if all(t in title_low for t in tokens):
        return True
    # Allow partial match in title when every token appears in title+description
    combined = f"{title_low}\n{(description or '').lower()}"
    title_hits = sum(1 for t in tokens if t in title_low)
    return title_hits >= max(1, len(tokens) - 1) and all(t in combined for t in tokens)


def within_days(posted_at: datetime | None, days: int, keep_unknown: bool = False) -> bool:
    if days <= 0:
        return True
    if posted_at is None:
        return keep_unknown
    ts = posted_at
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    return ts >= cutoff
