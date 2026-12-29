from pathlib import Path

import pytest

from jobfit.io_utils import load_profile
from jobfit.models import Basics, BulletItem, ExperienceItem, MasterProfile

ROOT = Path(__file__).resolve().parents[1]


def test_sample_profile_loads_cleanly():
    profile = load_profile(ROOT / "examples" / "experience.yaml")
    assert profile.basics.name == "Aarav Mehta"
    idx = profile.index_all()
    assert "exp_payflow_b1" in idx
    assert "proj_ledgerlite" in idx
    assert "sk_postgres" in idx


def test_duplicate_ids_rejected():
    with pytest.raises(ValueError, match="Duplicate ID"):
        MasterProfile(
            basics=Basics(name="Test", email="test@local.test"),
            experience=[
                ExperienceItem(
                    id="dup_1",
                    company="A",
                    role="Eng",
                    bullets=[BulletItem(id="dup_1", text="Did work")],
                )
            ],
        )
