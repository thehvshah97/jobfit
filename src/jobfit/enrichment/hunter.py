"""Optional Hunter.io Email Finder adapter (BYOK). Never fabricates or guesses emails."""

from __future__ import annotations

import httpx

from jobfit.models import ContactInfo


def find_email_hunter(
    full_name: str,
    domain: str,
    api_key: str,
    timeout: float = 15.0,
) -> ContactInfo:
    clean_name = full_name.strip()
    clean_domain = domain.strip().lower().removeprefix("https://").removeprefix("http://").split("/")[0]
    parts = clean_name.split()
    if len(parts) < 2 or not clean_domain:
        raise ValueError("Both full name (first and last) and company domain are required.")

    first_name = parts[0]
    last_name = parts[-1]

    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        resp = client.get(
            "https://api.hunter.io/v2/email-finder",
            params={
                "domain": clean_domain,
                "first_name": first_name,
                "last_name": last_name,
                "api_key": api_key,
            },
        )
        resp.raise_for_status()
        data = (resp.json() or {}).get("data") or {}

    email = data.get("email")
    score = data.get("score")
    verif = (data.get("verification") or {}).get("status") or ""

    if not email:
        return ContactInfo(
            value="",
            kind="email",
            source="hunter",
            status="not_found",
            confidence=None,
            note="Hunter returned no matching email for this name and domain.",
        )

    status_map = {
        "valid": "verified",
        "accept_all": "accept_all",
        "invalid": "risky",
        "disposable": "risky",
        "webmail": "unknown",
    }
    status = status_map.get(verif, "unknown")
    if status == "unknown" and isinstance(score, int) and score < 70:
        status = "risky"

    return ContactInfo(
        value=email,
        kind="email",
        source="hunter",
        status=status,
        confidence=score if isinstance(score, int) else None,
        note=f"Hunter verification status: {verif or 'unspecified'}",
    )
