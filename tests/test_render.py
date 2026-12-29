from pathlib import Path

from jobfit.engine.jd_parser import parse_jd_local
from jobfit.engine.selector import select_local
from jobfit.engine.verifier import verify_bundle
from jobfit.engine.writer import draft_cold_email, draft_cover_letter
from jobfit.io_utils import load_profile
from jobfit.models import TailoredBundle
from jobfit.render.markdown_html import write_application_files
from jobfit.render.typst_render import _drop_lowest_item
from jobfit.sources.manual import load_manual_jd

ROOT = Path(__file__).resolve().parents[1]


def test_write_application_files(tmp_path: Path):
    profile = load_profile(ROOT / "examples" / "experience.yaml")
    job = load_manual_jd(
        str(ROOT / "examples" / "sample_jd.txt"),
        company="KaveriPay",
        title="Senior Backend Engineer",
    )
    parsed = parse_jd_local(job, profile=profile)
    sel = select_local(profile, job, parsed)
    cl = draft_cover_letter(profile, job, parsed, sel)
    ce = draft_cold_email(profile, job, parsed, sel)
    ver = verify_bundle(profile, parsed, sel, cl, ce)
    bundle = TailoredBundle(
        job=job,
        parsed_jd=parsed,
        selection=sel,
        cover_letter=cl,
        cold_email=ce,
        verification=ver,
    )

    paths = write_application_files(profile, bundle, tmp_path / "out")
    for key in ("resume_md", "resume_html", "cover_letter_md", "cover_letter_html", "cold_email_md", "gap_report_md", "bundle_json"):
        assert paths[key].exists()
    gap_text = paths["gap_report_md"].read_text(encoding="utf-8")
    assert "Kubernetes" in gap_text
    assert "careers@kaveripay.in" in gap_text
    assert "PASSED" in gap_text


def test_autofit_drops_lowest_scored_item():
    payload = {
        "projects": [
            {"id": "p1", "score": 10.0, "bullets": ["a", "b"]},
            {"id": "p2", "score": 2.0, "bullets": ["x", "y"]},
        ],
        "experience": [],
        "achievements": [],
    }
    assert _drop_lowest_item(payload) is True
    assert payload["projects"][1]["bullets"] == ["x"]
    assert payload["projects"][0]["bullets"] == ["a", "b"]
