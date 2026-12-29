from pathlib import Path

from jobfit.engine.jd_parser import parse_jd_local
from jobfit.engine.selector import select_items, select_local
from jobfit.engine.verifier import verify_bundle
from jobfit.engine.writer import draft_cold_email, draft_cover_letter
from jobfit.io_utils import load_profile
from jobfit.models import ColdEmailDraft, CoverLetterDraft
from jobfit.sources.manual import load_manual_jd

ROOT = Path(__file__).resolve().parents[1]


class FakeLLM:
    is_local = False
    provider = "fake"

    def complete_json(self, system_prompt: str, user_prompt: str, timeout: float = 60.0):
        return {
            "summary_id": "sum_backend",
            "selected_experience": [
                {
                    "experience_id": "exp_payflow",
                    "score": 10.0,
                    "rationale": "Strong match",
                    "bullet_ids": ["exp_payflow_b1", "hallucinated_bullet_id"],
                }
            ],
            "selected_projects": [
                {
                    "project_id": "proj_ledgerlite",
                    "score": 9.0,
                    "rationale": "Payments ledger match",
                    "bullet_ids": ["proj_ledgerlite_b1"],
                },
                {
                    "project_id": "fake_project_id",
                    "score": 8.0,
                    "rationale": "Should be stripped",
                    "bullet_ids": ["fake_b"],
                },
            ],
            "selected_skill_ids": ["sk_go", "sk_fake_k8s"],
            "gaps": [],
        }


def test_local_tailoring_selects_relevant_project_and_reports_honest_gaps():
    profile = load_profile(ROOT / "examples" / "experience.yaml")
    job = load_manual_jd(
        str(ROOT / "examples" / "sample_jd.txt"),
        company="KaveriPay",
        title="Senior Backend Engineer",
        location="Bengaluru, India",
    )
    parsed = parse_jd_local(job, profile=profile)
    selection = select_local(profile, job, parsed)

    assert selection.summary_id == "sum_backend"
    assert selection.selected_projects[0].project_id == "proj_ledgerlite"

    gap_names = {g.requirement.lower() for g in selection.gaps}
    assert "kubernetes" in gap_names
    assert "terraform" in gap_names
    assert parsed.explicit_emails == ["careers@kaveripay.in"]
    assert parsed.poster_name == "Priya Nair"

    cl = draft_cover_letter(profile, job, parsed, selection)
    ce = draft_cold_email(profile, job, parsed, selection)
    ver = verify_bundle(profile, parsed, selection, cl, ce)
    assert ver.passed is True
    assert ver.unknown_ids == []
    assert ver.unverified_numbers == []
    assert ver.gap_terms_claimed == []


def test_llm_unknown_ids_are_stripped():
    profile = load_profile(ROOT / "examples" / "experience.yaml")
    job = load_manual_jd(str(ROOT / "examples" / "sample_jd.txt"), company="KaveriPay")
    parsed = parse_jd_local(job, profile=profile)
    sel = select_items(profile, job, parsed, llm=FakeLLM())

    assert "hallucinated_bullet_id" in sel.rejected_ids
    assert "fake_project_id" in sel.rejected_ids
    assert "sk_fake_k8s" in sel.rejected_ids
    valid_idx = profile.index_all()
    assert all(item_id in valid_idx for item_id in sel.all_selected_ids())


def test_verifier_catches_hallucinated_metrics_and_claimed_gaps():
    profile = load_profile(ROOT / "examples" / "experience.yaml")
    job = load_manual_jd(str(ROOT / "examples" / "sample_jd.txt"), company="KaveriPay")
    parsed = parse_jd_local(job, profile=profile)
    sel = select_local(profile, job, parsed)

    bad_cl = CoverLetterDraft(
        subject="Test",
        salutation="Hi,",
        paragraphs=["I scaled Kubernetes clusters and boosted revenue by 99%."],
        signoff="Best,",
        source_ids=["nonexistent_id"],
    )
    bad_ce = ColdEmailDraft(to="", subject="Hi", body="I saved $5M in cloud spend.", source_ids=[])
    ver = verify_bundle(profile, parsed, sel, bad_cl, bad_ce)

    assert ver.passed is False
    assert "nonexistent_id" in ver.unknown_ids
    assert any("99%" in n for n in ver.unverified_numbers)
    assert any("$5M" in n for n in ver.unverified_numbers)
    assert "Kubernetes" in ver.gap_terms_claimed
