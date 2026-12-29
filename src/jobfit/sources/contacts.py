"""Verbatim contact/email extraction from job descriptions (never guesses emails)."""

from __future__ import annotations

import re

from jobfit.models import ContactInfo

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,24}\b")

IGNORED_DOMAINS = {
    "example.com",
    "example.org",
    "example.net",
    "domain.com",
    "company.com",
    "email.com",
    "sentry.io",
    "wixpress.com",
}

IGNORED_PREFIXES = (
    "noreply@",
    "no-reply@",
    "donotreply@",
    "do-not-reply@",
    "mailer-daemon@",
    "postmaster@",
    "privacy@",
    "legal@",
    "dmca@",
    "abuse@",
)

IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp")

POSTER_PATTERNS = [
    re.compile(
        r"(?i:hiring manager|posted by|recruiter|contact person)[ \t]*[:\-][ \t]*([A-Z][a-z]+(?:[ \t]+[A-Z][a-z]+){1,2})"
    ),
    re.compile(
        r"(?i:reach out to|email|message)[ \t]+([A-Z][a-z]+[ \t]+[A-Z][a-z]+)(?:[ \t]+at|[ \t]+on|[ \t]*\(|\.|,)"
    ),
]


def extract_explicit_emails(text: str) -> list[str]:
    if not text:
        return []
    found: list[str] = []
    seen: set[str] = set()
    for match in EMAIL_RE.findall(text):
        email = match.strip().rstrip(".,;:)").lower()
        if email in seen:
            continue
        if any(email.endswith(ext) for ext in IMAGE_EXTS):
            continue
        if any(email.startswith(prefix) for prefix in IGNORED_PREFIXES):
            continue
        domain = email.split("@", 1)[1]
        if domain in IGNORED_DOMAINS:
            continue
        seen.add(email)
        found.append(email)
    return found


def extract_poster_name(text: str) -> str:
    if not text:
        return ""
    for pat in POSTER_PATTERNS:
        m = pat.search(text)
        if m:
            candidate = m.group(1).strip()
            # Avoid common false positives
            if candidate.lower() in {"hiring team", "talent team", "our team", "the team"}:
                continue
            return candidate
    return ""


def extract_contacts_from_jd(text: str) -> list[ContactInfo]:
    emails = extract_explicit_emails(text)
    return [
        ContactInfo(
            value=email,
            kind="email",
            source="jd_text",
            status="verbatim",
            note="Extracted verbatim from job description.",
        )
        for email in emails
    ]
