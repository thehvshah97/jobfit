"""Zero-dependency Markdown, print-ready HTML, and structured JSON rendering."""

from __future__ import annotations

import html
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from jobfit.models import MasterProfile, TailoredBundle


def build_resume_payload(profile: MasterProfile, bundle: TailoredBundle) -> dict[str, Any]:
    idx = profile.index_all()
    sel = bundle.selection

    summary_text = ""
    if sel.summary_id and sel.summary_id in idx:
        summary_text = idx[sel.summary_id][1].text

    grouped_skills: dict[str, list[str]] = defaultdict(list)
    for sid in sel.selected_skill_ids:
        entry = idx.get(sid)
        if entry and entry[0] == "skill":
            sk = entry[1]
            grouped_skills[sk.category].append(sk.name)

    experiences: list[dict[str, Any]] = []
    for e_sel in sel.selected_experience:
        entry = idx.get(e_sel.experience_id)
        if not entry or entry[0] != "experience":
            continue
        exp = entry[1]
        bullets = [idx[bid][1].text for bid in e_sel.bullet_ids if bid in idx]
        experiences.append(
            {
                "id": exp.id,
                "role": exp.role,
                "company": exp.company,
                "location": exp.location,
                "start_date": exp.start_date,
                "end_date": exp.end_date,
                "roles": [r.model_dump() for r in exp.roles],
                "score": e_sel.score,
                "bullets": bullets,
            }
        )

    projects: list[dict[str, Any]] = []
    for p_sel in sel.selected_projects:
        entry = idx.get(p_sel.project_id)
        if not entry or entry[0] != "project":
            continue
        proj = entry[1]
        bullets = [idx[bid][1].text for bid in p_sel.bullet_ids if bid in idx]
        projects.append(
            {
                "id": proj.id,
                "name": proj.name,
                "url": proj.url,
                "date": proj.date,
                "tech": proj.tech,
                "score": p_sel.score,
                "bullets": bullets,
            }
        )

    education = [
        {
            "institution": edu.institution,
            "degree": edu.degree,
            "location": edu.location,
            "start_date": edu.start_date,
            "end_date": edu.end_date,
            "details": edu.details,
        }
        for edu in profile.education
    ]

    achievements = [
        idx[aid][1].text for aid in sel.selected_achievement_ids if aid in idx
    ]

    return {
        "basics": {
            "name": profile.basics.name,
            "email": profile.basics.email,
            "phone": profile.basics.phone,
            "location": profile.basics.location,
            "linkedin": profile.basics.linkedin,
            "github": profile.basics.github,
            "portfolio": profile.basics.portfolio,
        },
        "summary": summary_text,
        "skills": [{"category": k, "items": v} for k, v in grouped_skills.items()],
        "experience": experiences,
        "projects": projects,
        "education": education,
        "achievements": achievements,
    }


def build_cover_letter_payload(profile: MasterProfile, bundle: TailoredBundle) -> dict[str, Any]:
    return {
        "basics": {
            "name": profile.basics.name,
            "email": profile.basics.email,
            "phone": profile.basics.phone,
            "location": profile.basics.location,
            "linkedin": profile.basics.linkedin,
            "github": profile.basics.github,
        },
        "date": datetime.now(timezone.utc).strftime("%B %d, %Y"),
        "company": bundle.parsed_jd.company or bundle.job.company,
        "subject": bundle.cover_letter.subject,
        "salutation": bundle.cover_letter.salutation,
        "paragraphs": bundle.cover_letter.paragraphs,
        "signoff": bundle.cover_letter.signoff,
    }


def render_resume_markdown(payload: dict[str, Any]) -> str:
    b = payload["basics"]
    contacts = [
        v
        for v in (b["location"], b["email"], b["phone"], b["linkedin"], b["github"], b["portfolio"])
        if v
    ]
    lines: list[str] = [f"# {b['name']}", " | ".join(contacts), ""]

    if payload["summary"]:
        lines.extend(["## Summary", payload["summary"], ""])

    if payload["skills"]:
        lines.append("## Skills")
        for g in payload["skills"]:
            lines.append(f"- **{g['category']}:** {', '.join(g['items'])}")
        lines.append("")

    if payload["experience"]:
        lines.append("## Experience")
        for exp in payload["experience"]:
            lines.append(f"### {exp['role']} — {exp['company']} ({exp['start_date']} – {exp['end_date']})")
            if exp["location"]:
                lines.append(f"*{exp['location']}*")
            if exp.get("roles"):
                for rp in exp["roles"]:
                    lines.append(f"- *{rp['role']}* ({rp['start_date']} – {rp['end_date']})")
            for bullet in exp["bullets"]:
                lines.append(f"- {bullet}")
            lines.append("")

    if payload["projects"]:
        lines.append("## Projects")
        for proj in payload["projects"]:
            tech = f" ({', '.join(proj['tech'])})" if proj["tech"] else ""
            header = f"### {proj['name']}{tech}"
            if proj["date"]:
                header += f" — {proj['date']}"
            lines.append(header)
            if proj["url"]:
                lines.append(f"<{proj['url']}>")
            for bullet in proj["bullets"]:
                lines.append(f"- {bullet}")
            lines.append("")

    if payload["education"]:
        lines.append("## Education")
        for edu in payload["education"]:
            period = f"{edu['start_date']} – {edu['end_date']}" if edu["start_date"] else edu["end_date"]
            lines.append(f"### {edu['degree']} — {edu['institution']} ({period})")
            if edu["details"]:
                lines.append(" • ".join(edu["details"]))
            lines.append("")

    if payload["achievements"]:
        lines.append("## Achievements")
        for ach in payload["achievements"]:
            lines.append(f"- {ach}")
        lines.append("")

    return "\n".join(lines).strip() + "\n"


def render_resume_html(payload: dict[str, Any]) -> str:
    esc = html.escape
    b = payload["basics"]
    contacts = " &nbsp;|&nbsp; ".join(
        esc(v)
        for v in (b["location"], b["email"], b["phone"], b["linkedin"], b["github"], b["portfolio"])
        if v
    )

    sections: list[str] = []
    if payload["summary"]:
        sections.append(f"<section><h2>Summary</h2><p>{esc(payload['summary'])}</p></section>")

    if payload["skills"]:
        rows = "".join(
            f"<p class='skill-row'><strong>{esc(g['category'])}:</strong> {esc(', '.join(g['items']))}</p>"
            for g in payload["skills"]
        )
        sections.append(f"<section><h2>Skills</h2>{rows}</section>")

    if payload["experience"]:
        blocks = []
        for exp in payload["experience"]:
            bullets = "".join(f"<li>{esc(x)}</li>" for x in exp["bullets"])
            loc = f"<div class='meta'>{esc(exp['location'])}</div>" if exp["location"] else ""
            blocks.append(
                f"<div class='item'><div class='item-head'>"
                f"<strong>{esc(exp['role'])}</strong> — {esc(exp['company'])}"
                f"<span>{esc(exp['start_date'])} – {esc(exp['end_date'])}</span></div>"
                f"{loc}<ul>{bullets}</ul></div>"
            )
        sections.append(f"<section><h2>Experience</h2>{''.join(blocks)}</section>")

    if payload["projects"]:
        blocks = []
        for proj in payload["projects"]:
            tech = f" <span class='tech'>— {esc(', '.join(proj['tech']))}</span>" if proj["tech"] else ""
            link = f"<div class='meta'><a href='{esc(proj['url'])}'>{esc(proj['url'])}</a></div>" if proj["url"] else ""
            bullets = "".join(f"<li>{esc(x)}</li>" for x in proj["bullets"])
            blocks.append(
                f"<div class='item'><div class='item-head'>"
                f"<span><strong>{esc(proj['name'])}</strong>{tech}</span>"
                f"<span>{esc(proj['date'])}</span></div>{link}<ul>{bullets}</ul></div>"
            )
        sections.append(f"<section><h2>Projects</h2>{''.join(blocks)}</section>")

    if payload["education"]:
        blocks = []
        for edu in payload["education"]:
            period = f"{edu['start_date']} – {edu['end_date']}" if edu["start_date"] else edu["end_date"]
            details = f"<div class='meta'>{esc(' • '.join(edu['details']))}</div>" if edu["details"] else ""
            blocks.append(
                f"<div class='item'><div class='item-head'>"
                f"<strong>{esc(edu['degree'])}</strong> — {esc(edu['institution'])}"
                f"<span>{esc(period)}</span></div>{details}</div>"
            )
        sections.append(f"<section><h2>Education</h2>{''.join(blocks)}</section>")

    if payload["achievements"]:
        items = "".join(f"<li>{esc(a)}</li>" for a in payload["achievements"])
        sections.append(f"<section><h2>Achievements</h2><ul>{items}</ul></section>")

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>{esc(b['name'])} — Resume</title>
  <style>
    @page {{ size: A4; margin: 0.45in; }}
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif; color: #111; line-height: 1.32; font-size: 9.5pt; max-width: 780px; margin: 0 auto; padding: 12px; }}
    header {{ text-align: center; margin-bottom: 10px; }}
    h1 {{ font-size: 18pt; margin: 0 0 3px; }}
    .contacts {{ font-size: 8.6pt; color: #333; }}
    h2 {{ font-size: 9.8pt; text-transform: uppercase; letter-spacing: 0.06em; border-bottom: 1px solid #333; margin: 10px 0 5px; padding-bottom: 1px; }}
    .item {{ margin-bottom: 6px; }}
    .item-head {{ display: flex; justify-content: space-between; gap: 12px; font-size: 9.4pt; }}
    .meta {{ font-size: 8.4pt; color: #555; }}
    .tech {{ font-size: 8.8pt; color: #444; }}
    ul {{ margin: 3px 0 0 18px; padding: 0; }}
    li {{ margin-bottom: 2px; }}
    .skill-row {{ margin: 2px 0; }}
    p {{ margin: 3px 0; }}
  </style>
</head>
<body>
  <header><h1>{esc(b['name'])}</h1><div class="contacts">{contacts}</div></header>
  {''.join(sections)}
</body>
</html>
"""


def render_cover_letter_html(payload: dict[str, Any]) -> str:
    esc = html.escape
    b = payload["basics"]
    contacts = " &nbsp;|&nbsp; ".join(
        esc(v) for v in (b["location"], b["email"], b["phone"], b["linkedin"], b["github"]) if v
    )
    paras = []
    for p in payload["paragraphs"]:
        if "\n- " in p or p.startswith("- "):
            head, *rest = p.splitlines()
            items = []
            intro = ""
            if head.startswith("- "):
                items.append(head[2:].strip())
            else:
                intro = f"<p>{esc(head)}</p>"
            for line in rest:
                if line.strip().startswith("- "):
                    items.append(line.strip()[2:].strip())
                elif line.strip():
                    items.append(line.strip())
            paras.append(f"{intro}<ul>{''.join(f'<li>{esc(i)}</li>' for i in items)}</ul>")
        else:
            paras.append(f"<p>{esc(p)}</p>")

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>{esc(b['name'])} — Cover Letter</title>
  <style>
    @page {{ size: A4; margin: 0.75in; }}
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif; color: #111; line-height: 1.5; font-size: 10pt; max-width: 720px; margin: 0 auto; padding: 16px; }}
    h1 {{ font-size: 16pt; margin: 0 0 3px; }}
    .contacts {{ font-size: 8.8pt; color: #444; padding-bottom: 10px; border-bottom: 1px solid #333; margin-bottom: 18px; }}
    .meta {{ color: #444; font-size: 9.4pt; margin-bottom: 16px; }}
    ul {{ margin: 4px 0 12px 20px; }}
    li {{ margin-bottom: 4px; }}
  </style>
</head>
<body>
  <h1>{esc(b['name'])}</h1>
  <div class="contacts">{contacts}</div>
  <div class="meta">{esc(payload['date'])}<br/><strong>{esc(payload['company'])}</strong><br/>Subject: {esc(payload['subject'])}</div>
  <p>{esc(payload['salutation'])}</p>
  {''.join(paras)}
  <p>{esc(payload['signoff'])}<br/><strong>{esc(b['name'])}</strong></p>
</body>
</html>
"""


def render_gap_report(bundle: TailoredBundle) -> str:
    job = bundle.job
    sel = bundle.selection
    ver = bundle.verification

    lines = [
        f"# Application Report: {job.title} @ {job.company}",
        "",
        f"- **Source:** {job.source}",
        f"- **Location:** {job.location or 'Unspecified'}",
        f"- **Apply URL:** {job.best_apply_url or 'N/A (manual JD)'}",
        f"- **Selection Provider:** {sel.provider}",
        f"- **Zero-Hallucination Check:** {'PASSED' if ver.passed else 'REVIEW NEEDED'}",
        "",
    ]

    if job.contacts or job.poster_name:
        lines.append("## Extracted Contacts (never guessed)")
        if job.poster_name:
            lines.append(f"- **Poster / Hiring Manager (from JD):** {job.poster_name}")
        for c in job.contacts:
            conf = f", confidence {c.confidence}%" if c.confidence is not None else ""
            lines.append(f"- **{c.kind.title()}:** `{c.value}` (source: `{c.source}`, status: `{c.status}`{conf})")
        lines.append("")

    lines.append("## Matched Requirements")
    if sel.matched_requirements:
        for m in sel.matched_requirements:
            ids = ", ".join(f"`{i}`" for i in m.supported_by_ids) or "profile text"
            lines.append(f"- **{m.requirement}** — supported by {ids}")
    else:
        lines.append("- None automatically matched.")
    lines.append("")

    lines.append("## Honest Gaps (omitted rather than fabricated)")
    if sel.gaps:
        for g in sel.gaps:
            lines.append(f"- **{g.requirement}** (`{g.category}`) — {g.reason}")
    else:
        lines.append("- No missing requirements detected.")
    lines.append("")

    lines.append("## Selected Projects & Rationale")
    for p in sel.selected_projects:
        lines.append(f"- `{p.project_id}` (score {p.score}): {p.rationale} | bullets: {', '.join(f'`{b}`' for b in p.bullet_ids)}")
    lines.append("")

    lines.append("## Verification Details")
    lines.append(f"- Unknown IDs: {ver.unknown_ids or 'None'}")
    lines.append(f"- Unverified Numbers: {ver.unverified_numbers or 'None'}")
    lines.append(f"- Gap Terms Claimed in Drafts: {ver.gap_terms_claimed or 'None'}")
    for w in ver.warnings:
        lines.append(f"- Warning: {w}")
    lines.append("")
    return "\n".join(lines)


def write_application_files(
    profile: MasterProfile,
    bundle: TailoredBundle,
    out_dir: Path,
) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    resume_payload = build_resume_payload(profile, bundle)
    cover_payload = build_cover_letter_payload(profile, bundle)

    paths: dict[str, Path] = {}

    resume_data_path = out_dir / "resume_data.json"
    resume_data_path.write_text(json.dumps(resume_payload, indent=2), encoding="utf-8")
    paths["resume_data"] = resume_data_path

    cover_data_path = out_dir / "cover_letter_data.json"
    cover_data_path.write_text(json.dumps(cover_payload, indent=2), encoding="utf-8")
    paths["cover_letter_data"] = cover_data_path

    resume_md = out_dir / "resume.md"
    resume_md.write_text(render_resume_markdown(resume_payload), encoding="utf-8")
    paths["resume_md"] = resume_md

    resume_html = out_dir / "resume.html"
    resume_html.write_text(render_resume_html(resume_payload), encoding="utf-8")
    paths["resume_html"] = resume_html

    cover_md = out_dir / "cover_letter.md"
    cover_md.write_text(
        f"# {bundle.cover_letter.subject}\n\n{bundle.cover_letter.full_text(profile.basics.name)}\n",
        encoding="utf-8",
    )
    paths["cover_letter_md"] = cover_md

    cover_html = out_dir / "cover_letter.html"
    cover_html.write_text(render_cover_letter_html(cover_payload), encoding="utf-8")
    paths["cover_letter_html"] = cover_html

    cold_md = out_dir / "cold_email.md"
    cold_md.write_text(
        "\n".join(
            [
                f"# Cold Email / DM Draft",
                "",
                f"- **To:** {bundle.cold_email.to or '(not listed in JD — find recruiter manually or run `jobfit enrich`)'}",
                f"- **Subject:** {bundle.cold_email.subject}",
                f"- **Note:** {bundle.cold_email.note}",
                f"- **Source IDs:** {', '.join(f'`{s}`' for s in bundle.cold_email.source_ids)}",
                "",
                "---",
                "",
                bundle.cold_email.body,
                "",
            ]
        ),
        encoding="utf-8",
    )
    paths["cold_email_md"] = cold_md

    gap_md = out_dir / "gap_report.md"
    gap_md.write_text(render_gap_report(bundle), encoding="utf-8")
    paths["gap_report_md"] = gap_md

    bundle_json = out_dir / "bundle.json"
    bundle_json.write_text(bundle.model_dump_json(indent=2), encoding="utf-8")
    paths["bundle_json"] = bundle_json

    return paths
