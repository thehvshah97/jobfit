from datetime import datetime, timedelta, timezone

from jobfit.models import ContactInfo, JobPosting
from jobfit.sources.base import matches_location, matches_role, within_days
from jobfit.sources.contacts import extract_explicit_emails, extract_poster_name
from jobfit.sources.dedupe import dedupe_jobs


def test_india_city_aliases():
    assert matches_location("Bangalore, Karnataka, India", "Bengaluru")
    assert matches_location("BLR (Hybrid)", "bengaluru")
    assert matches_location("Gurgaon, Haryana", "Delhi")
    assert matches_location("Mumbai, India", "Bombay")
    assert matches_location("Remote - India", "Pune", include_remote=True)
    assert not matches_location("Chennai, India", "Pune", include_remote=False)


def test_within_days_filter():
    recent = datetime.now(timezone.utc) - timedelta(days=3)
    old = datetime.now(timezone.utc) - timedelta(days=20)
    assert within_days(recent, 7)
    assert not within_days(old, 7)
    assert not within_days(None, 7, keep_unknown=False)


def test_role_matching():
    assert matches_role("Senior Backend Engineer", "Python Go APIs", "Backend Engineer")
    assert not matches_role("Account Executive", "Sales quota", "Backend Engineer")


def test_verbatim_contact_extraction():
    text = (
        "Hiring Manager: Priya Nair\n"
        "Send questions to careers@kaveripay.in or noreply@kaveripay.in. "
        "Fake logo@2x.png and user@example.com should be ignored."
    )
    assert extract_explicit_emails(text) == ["careers@kaveripay.in"]
    assert extract_poster_name(text) == "Priya Nair"


def test_dedupe_prefers_direct_ats_and_merges_contacts():
    agg = JobPosting(
        id="adzuna-1",
        source="adzuna",
        title="Backend Engineer",
        company="KaveriPay Pvt Ltd",
        location="Bangalore",
        url="https://adzuna.in/job/1",
        apply_url="https://adzuna.in/job/1",
        description="Short desc",
        contacts=[ContactInfo(value="jobs@kaveripay.in", source="jd_text", status="verbatim")],
    )
    ats = JobPosting(
        id="gh-1",
        source="greenhouse",
        title="Backend Engineer",
        company="KaveriPay",
        location="Bengaluru, India",
        url="https://boards.greenhouse.io/kaveripay/jobs/123",
        apply_url="https://boards.greenhouse.io/kaveripay/jobs/123",
        description="Full detailed job description here",
    )
    result = dedupe_jobs([agg, ats])
    assert len(result) == 1
    assert result[0].source == "greenhouse"
    assert result[0].apply_url == "https://boards.greenhouse.io/kaveripay/jobs/123"
    assert [c.value for c in result[0].contacts] == ["jobs@kaveripay.in"]
