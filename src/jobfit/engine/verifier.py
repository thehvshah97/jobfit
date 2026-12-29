"""Strict provenance and anti-hallucination verifier."""

from __future__ import annotations

import re

from jobfit.models import (
    ColdEmailDraft,
    CoverLetterDraft,
    MasterProfile,
    ParsedJD,
    TailorSelection,
    VerificationReport,
)

# Matches percentages, currencies, multipliers, large counts, and "N+ years" style metrics
NUMBER_METRIC_RE = re.compile(
    r"(?:[$₹€£]\s?\d[\d.,]*\s?[kKmMbB]?(?![a-zA-Z0-9])"
    r"|\b\d[\d.,]*\s?(?:%|\+)(?!\w)"
    r"|\b\d[\d.,]*\s?(?:x|ms|s|k|K|M|B|years?|yrs?)\b"
    r"|\b\d{2,}[\d.,]*\b)"
)


def _normalize_number(token: str) -> str:
    return re.sub(r"[\s,]", "", token).lower()


def _extract_metrics(text: str) -> list[str]:
    return [m.strip() for m in NUMBER_METRIC_RE.findall(text or "") if m.strip()]


def _term_present(term: str, text_low: str) -> bool:
    t = term.lower().strip()
    if not t:
        return False
    escaped = re.escape(t)
    prefix = r"(?<![a-z0-9])" if t[0].isalnum() else ""
    suffix = r"(?![a-z0-9])" if t[-1].isalnum() else ""
    return re.search(f"{prefix}{escaped}{suffix}", text_low) is not None


def verify_bundle(
    profile: MasterProfile,
    parsed_jd: ParsedJD,
    selection: TailorSelection,
    cover_letter: CoverLetterDraft,
    cold_email: ColdEmailDraft,
) -> VerificationReport:
    idx = profile.index_all()

    # 1. Verify every ID exists in the master profile
    referenced_ids = list(
        dict.fromkeys(
            [
                *selection.all_selected_ids(),
                *cover_letter.source_ids,
                *cold_email.source_ids,
            ]
        )
    )
    unknown_ids = [item_id for item_id in referenced_ids if item_id not in idx]

    # 2. Verify numbers/metrics in cover letter and cold email exist in ground-truth sources
    source_texts = profile.text_for_ids(selection.all_selected_ids())
    # Include JD text + education + dates so referencing role/year/company numbers isn't a false positive
    for edu in profile.education:
        source_texts.extend([edu.start_date, edu.end_date, *edu.details])
    for exp in profile.experience:
        source_texts.extend([exp.start_date, exp.end_date])
    source_texts.append(parsed_jd.raw_text)

    allowed_metrics = {_normalize_number(m) for txt in source_texts for m in _extract_metrics(txt)}
    draft_combined = f"{cover_letter.full_text(profile.basics.name)}\n\n{cold_email.body}"

    unverified_numbers: list[str] = []
    for metric in _extract_metrics(draft_combined):
        norm = _normalize_number(metric)
        if norm not in allowed_metrics:
            unverified_numbers.append(metric)
    unverified_numbers = list(dict.fromkeys(unverified_numbers))

    # 3. Verify no missing/gap skill is claimed as user experience in drafts
    gap_terms_claimed: list[str] = []
    draft_low = draft_combined.lower()
    for gap in selection.gaps:
        if gap.category == "must_have" and _term_present(gap.requirement, draft_low):
            gap_terms_claimed.append(gap.requirement)
    gap_terms_claimed = list(dict.fromkeys(gap_terms_claimed))

    warnings: list[str] = []
    if selection.rejected_ids:
        warnings.append(
            f"Stripped {len(selection.rejected_ids)} unknown ID(s) returned by the LLM: "
            f"{', '.join(selection.rejected_ids)}"
        )

    passed = not unknown_ids and not unverified_numbers and not gap_terms_claimed
    return VerificationReport(
        passed=passed,
        unknown_ids=unknown_ids,
        unverified_numbers=unverified_numbers,
        gap_terms_claimed=gap_terms_claimed,
        warnings=warnings,
    )
