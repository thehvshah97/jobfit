"""YAML/JSON loading, saving, and slug helpers."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

import yaml

from jobfit.models import CompaniesConfig, JobPosting, MasterProfile


def load_profile(path: Path) -> MasterProfile:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Profile file '{path}' must be a YAML mapping.")
    return MasterProfile.model_validate(raw)


def load_companies(path: Path) -> CompaniesConfig:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not raw:
        return CompaniesConfig()
    if not isinstance(raw, dict):
        raise ValueError(f"Companies file '{path}' must be a YAML mapping.")
    return CompaniesConfig.model_validate(raw)


def save_jobs(jobs: list[JobPosting], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = [j.model_dump(mode="json") for j in jobs]
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def load_jobs(path: Path) -> list[JobPosting]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError(f"Jobs file '{path}' must contain a JSON list.")
    return [JobPosting.model_validate(item) for item in raw]


def slugify(text: str, max_len: int = 48) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    if not slug:
        slug = "item"
    return slug[:max_len].strip("-")


def make_application_dir(base_dir: Path, company: str, title: str) -> Path:
    date_prefix = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    folder_name = f"{date_prefix}-{slugify(company, 24)}-{slugify(title, 32)}"
    out = base_dir / folder_name
    out.mkdir(parents=True, exist_ok=True)
    return out
