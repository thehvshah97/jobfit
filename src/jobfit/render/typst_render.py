"""Typst PDF compilation with automatic 1-page resume fitting."""

from __future__ import annotations

import copy
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any


def typst_available() -> bool:
    return shutil.which("typst") is not None


def count_pdf_pages(pdf_path: Path) -> int:
    """Zero-dependency approximate PDF page counter checking /Type /Page objects."""
    raw = pdf_path.read_bytes()
    matches = re.findall(rb"/Type\s*/Page\b(?!s)", raw)
    return max(len(matches), 1)


def _drop_lowest_item(payload: dict[str, Any]) -> bool:
    """Drop the single lowest-priority bullet or project to shrink resume to 1 page."""
    # 1. Try trimming bullets from the lowest-scored project (keeping at least 1 bullet)
    projects = payload.get("projects") or []
    trim_proj_candidates = [p for p in projects if len(p.get("bullets") or []) > 1]
    if trim_proj_candidates:
        target = min(trim_proj_candidates, key=lambda p: p.get("score", 0.0))
        target["bullets"].pop()
        return True

    # 2. Try trimming bullets from the lowest-scored experience (keeping at least 2 bullets)
    exps = payload.get("experience") or []
    trim_exp_candidates = [e for e in exps if len(e.get("bullets") or []) > 2]
    if trim_exp_candidates:
        target = min(trim_exp_candidates, key=lambda e: e.get("score", 0.0))
        target["bullets"].pop()
        return True

    # 3. Try dropping the lowest-scored project entirely (keeping at least 1 project)
    if len(projects) > 1:
        worst = min(range(len(projects)), key=lambda i: projects[i].get("score", 0.0))
        projects.pop(worst)
        return True

    # 4. Try dropping achievements if still overflowing
    if payload.get("achievements"):
        payload["achievements"].pop()
        return True

    return False


def compile_typst_pdf(template_path: Path, data_json_path: Path, output_pdf_path: Path) -> None:
    tpl = template_path.resolve()
    data = data_json_path.resolve()
    root_dir = Path(os.path.commonpath([str(tpl.parent), str(data.parent)]))
    rel_data = "/" + data.relative_to(root_dir).as_posix()
    cmd = [
        "typst",
        "compile",
        "--root",
        str(root_dir),
        str(tpl),
        str(output_pdf_path.resolve()),
        "--input",
        f"data={rel_data}",
    ]
    subprocess.run(cmd, check=True, capture_output=True, text=True)


def render_resume_pdf_autofit(
    template_path: Path,
    resume_data_path: Path,
    output_pdf_path: Path,
    max_pages: int = 1,
    max_attempts: int = 12,
) -> tuple[Path | None, int, str]:
    """Compile resume PDF and trim lowest-ranked items until page count <= max_pages."""
    if not typst_available():
        return None, 0, "Typst not installed (optional). Install via `brew install typst` for PDF output."
    if not template_path.exists():
        return None, 0, f"Template not found: {template_path}"

    payload = json.loads(resume_data_path.read_text(encoding="utf-8"))
    working = copy.deepcopy(payload)
    trimmed_steps = 0

    tmp_json = resume_data_path.with_name("resume_data_fit.json")
    try:
        for _ in range(max_attempts):
            tmp_json.write_text(json.dumps(working, indent=2), encoding="utf-8")
            compile_typst_pdf(template_path, tmp_json, output_pdf_path)
            pages = count_pdf_pages(output_pdf_path)
            if pages <= max_pages:
                msg = (
                    f"Compiled {pages}-page PDF"
                    + (f" (trimmed {trimmed_steps} lower-ranked item(s) to fit)." if trimmed_steps else ".")
                )
                return output_pdf_path, pages, msg
            if not _drop_lowest_item(working):
                return output_pdf_path, pages, f"Compiled {pages}-page PDF (minimum content floor reached)."
            trimmed_steps += 1
    finally:
        if tmp_json.exists():
            tmp_json.unlink()

    return output_pdf_path, count_pdf_pages(output_pdf_path), "Compiled PDF (reached auto-fit attempt limit)."


def render_cover_letter_pdf(
    template_path: Path,
    cover_data_path: Path,
    output_pdf_path: Path,
) -> tuple[Path | None, str]:
    if not typst_available():
        return None, "Typst not installed (optional). Install via `brew install typst` for PDF output."
    if not template_path.exists():
        return None, f"Template not found: {template_path}"
    compile_typst_pdf(template_path, cover_data_path, output_pdf_path)
    return output_pdf_path, "Compiled cover letter PDF."
