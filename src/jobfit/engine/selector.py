"""Zero-hallucination ID-based selector and gap analyzer."""

from __future__ import annotations

import re

from jobfit.engine.jd_parser import parse_jd_local
from jobfit.engine.llm import LLMClient
from jobfit.models import (
    GapItem,
    JobPosting,
    MasterProfile,
    ParsedJD,
    RequirementMatch,
    SelectedExperience,
    SelectedProject,
    SkillItem,
    TailorSelection,
)

SKILL_EQUIVALENTS = {
    "golang": "go",
    "go": "go",
    "k8s": "kubernetes",
    "kubernetes": "kubernetes",
    "postgres": "postgresql",
    "postgresql": "postgresql",
    "nodejs": "node.js",
    "node.js": "node.js",
    "js": "javascript",
    "javascript": "javascript",
    "ts": "typescript",
    "typescript": "typescript",
}


def _canon(term: str) -> str:
    norm = term.lower().strip()
    return SKILL_EQUIVALENTS.get(norm, norm)


def _tokenize(text: str) -> set[str]:
    return {t for t in re.split(r"[^a-z0-9+#.]+", (text or "").lower()) if len(t) >= 2}


def _term_in_text(term: str, text_low: str) -> bool:
    t = term.lower().strip()
    if not t:
        return False
    escaped = re.escape(t)
    prefix = r"(?<![a-z0-9])" if t[0].isalnum() else ""
    suffix = r"(?![a-z0-9])" if t[-1].isalnum() else ""
    return re.search(f"{prefix}{escaped}{suffix}", text_low) is not None


def _skill_matches_requirement(skill: SkillItem, req: str) -> bool:
    req_c = _canon(req)
    candidates = [skill.name, *skill.aliases]
    for cand in candidates:
        if _canon(cand) == req_c:
            return True
    return False


def _score_text_against_jd(
    text: str,
    tags: list[str],
    skill_ids: list[str],
    must_terms: list[str],
    nice_terms: list[str],
    kw_terms: list[str],
    skill_map: dict[str, SkillItem],
) -> tuple[float, list[str]]:
    combined_low = " ".join([text, *tags]).lower()
    skill_names = [skill_map[sid].name.lower() for sid in skill_ids if sid in skill_map]
    skill_aliases = [a.lower() for sid in skill_ids if sid in skill_map for a in skill_map[sid].aliases]
    combined_low = f"{combined_low} {' '.join(skill_names)} {' '.join(skill_aliases)}"
    tokens = _tokenize(combined_low)

    score = 0.0
    matched: list[str] = []

    for term in must_terms:
        if _term_in_text(term, combined_low) or _canon(term) in {_canon(t) for t in skill_names + skill_aliases}:
            score += 3.0
            matched.append(term)
    for term in nice_terms:
        if _term_in_text(term, combined_low) or _canon(term) in {_canon(t) for t in skill_names + skill_aliases}:
            score += 1.5
            matched.append(term)
    for kw in kw_terms:
        if kw.lower() in tokens:
            score += 0.6

    # Deduplicate matched labels preserving order
    unique_matched = list(dict.fromkeys(matched))
    return round(score, 2), unique_matched


def select_local(
    profile: MasterProfile,
    job: JobPosting,
    parsed_jd: ParsedJD,
    max_bullets_per_exp: int = 4,
    max_projects: int = 3,
    max_bullets_per_project: int = 3,
) -> TailorSelection:
    skill_map = {s.id: s for s in profile.skills}
    must_terms = parsed_jd.must_have_skills
    nice_terms = parsed_jd.nice_to_have_skills
    kw_terms = parsed_jd.domain_keywords

    # Build a searchable text index of the entire user profile for gap detection
    all_profile_text_parts: list[str] = []
    for sk in profile.skills:
        all_profile_text_parts.extend([sk.name, *sk.aliases])
    for exp in profile.experience:
        all_profile_text_parts.append(f"{exp.role} {exp.company}")
        for b in exp.bullets:
            all_profile_text_parts.extend([b.text, *b.tags])
    for proj in profile.projects:
        all_profile_text_parts.extend([proj.name, proj.description, *proj.tech, *proj.tags])
        for b in proj.bullets:
            all_profile_text_parts.extend([b.text, *b.tags])
    full_profile_low = " ".join(all_profile_text_parts).lower()

    # Summary variant selection
    summary_id: str | None = None
    if profile.basics.summaries:
        best_sum = max(
            profile.basics.summaries,
            key=lambda s: _score_text_against_jd(
                s.text, s.tags, [], must_terms, nice_terms, kw_terms, skill_map
            )[0],
        )
        summary_id = best_sum.id

    # Experience bullets ranked per role
    selected_exp: list[SelectedExperience] = []
    for exp in profile.experience:
        scored_bullets = []
        for idx, b in enumerate(exp.bullets):
            sc, matched = _score_text_against_jd(
                b.text, b.tags, b.skills, must_terms, nice_terms, kw_terms, skill_map
            )
            scored_bullets.append((sc, -idx, b, matched))
        scored_bullets.sort(key=lambda x: (x[0], x[1]), reverse=True)
        chosen = scored_bullets[:max_bullets_per_exp]
        total_score = round(sum(x[0] for x in chosen), 2)
        top_terms = list(dict.fromkeys(t for x in chosen for t in x[3]))[:5]
        rationale = (
            f"Matches {', '.join(top_terms)}" if top_terms else "Retained for chronological continuity."
        )
        selected_exp.append(
            SelectedExperience(
                experience_id=exp.id,
                score=total_score,
                rationale=rationale,
                bullet_ids=[x[2].id for x in chosen],
            )
        )

    # Projects ranked & filtered to top max_projects
    scored_projects = []
    for idx, proj in enumerate(profile.projects):
        bullet_scores = []
        for b_idx, b in enumerate(proj.bullets):
            b_sc, b_matched = _score_text_against_jd(
                b.text, b.tags, b.skills, must_terms, nice_terms, kw_terms, skill_map
            )
            bullet_scores.append((b_sc, -b_idx, b, b_matched))
        bullet_scores.sort(key=lambda x: (x[0], x[1]), reverse=True)
        proj_base_sc, proj_matched = _score_text_against_jd(
            f"{proj.name} {proj.description}",
            [*proj.tags, *proj.tech],
            [],
            must_terms,
            nice_terms,
            kw_terms,
            skill_map,
        )
        top_bullets = bullet_scores[:max_bullets_per_project]
        total = round(proj_base_sc + sum(x[0] for x in top_bullets), 2)
        all_matched = list(dict.fromkeys([*proj_matched, *(t for x in top_bullets for t in x[3])]))
        scored_projects.append((total, -idx, proj, top_bullets, all_matched))

    scored_projects.sort(key=lambda x: (x[0], x[1]), reverse=True)
    selected_projects: list[SelectedProject] = []
    for total, _, proj, top_bullets, matched in scored_projects[:max_projects]:
        rationale = (
            f"Highlights {', '.join(matched[:5])}" if matched else "Selected from top available projects."
        )
        selected_projects.append(
            SelectedProject(
                project_id=proj.id,
                score=total,
                rationale=rationale,
                bullet_ids=[x[2].id for x in top_bullets],
            )
        )

    # Skills: prioritize matched skills first, then remaining skills
    matched_skill_ids: list[str] = []
    other_skill_ids: list[str] = []
    all_reqs = [*must_terms, *nice_terms]
    for sk in profile.skills:
        if any(_skill_matches_requirement(sk, req) for req in all_reqs):
            matched_skill_ids.append(sk.id)
        else:
            other_skill_ids.append(sk.id)
    selected_skill_ids = [*matched_skill_ids, *other_skill_ids]

    # Requirement matches vs. explicit gaps (zero fabrication!)
    matched_requirements: list[RequirementMatch] = []
    gaps: list[GapItem] = []

    def check_requirement(req: str, category: str) -> None:
        support_ids: list[str] = []
        for sk in profile.skills:
            if _skill_matches_requirement(sk, req):
                support_ids.append(sk.id)
        for exp in profile.experience:
            for b in exp.bullets:
                text_l = f"{b.text} {' '.join(b.tags)}".lower()
                if _term_in_text(req, text_l) or _term_in_text(_canon(req), text_l):
                    support_ids.append(b.id)
        for proj in profile.projects:
            p_text = f"{proj.name} {proj.description} {' '.join(proj.tech)} {' '.join(proj.tags)}".lower()
            if _term_in_text(req, p_text) or _term_in_text(_canon(req), p_text):
                support_ids.append(proj.id)
            for b in proj.bullets:
                text_l = f"{b.text} {' '.join(b.tags)}".lower()
                if _term_in_text(req, text_l) or _term_in_text(_canon(req), text_l):
                    support_ids.append(b.id)

        if not support_ids and not _term_in_text(req, full_profile_low):
            gaps.append(GapItem(requirement=req, category=category))
        else:
            matched_requirements.append(
                RequirementMatch(requirement=req, supported_by_ids=list(dict.fromkeys(support_ids))[:6])
            )

    for req in must_terms:
        check_requirement(req, "must_have")
    for req in nice_terms:
        check_requirement(req, "nice_to_have")

    # Include achievements that match JD (up to 3)
    scored_ach = [
        (_score_text_against_jd(a.text, a.tags, a.skills, must_terms, nice_terms, kw_terms, skill_map)[0], a.id)
        for a in profile.achievements
    ]
    scored_ach.sort(key=lambda x: x[0], reverse=True)
    selected_ach_ids = [aid for _, aid in scored_ach[:3]]

    return TailorSelection(
        job_id=job.id,
        summary_id=summary_id,
        selected_experience=selected_exp,
        selected_projects=selected_projects,
        selected_skill_ids=selected_skill_ids,
        selected_achievement_ids=selected_ach_ids,
        matched_requirements=matched_requirements,
        gaps=gaps,
        provider="local",
        rejected_ids=[],
    )


def select_items(
    profile: MasterProfile,
    job: JobPosting,
    parsed_jd: ParsedJD,
    llm: LLMClient | None = None,
    max_bullets_per_exp: int = 4,
    max_projects: int = 3,
    max_bullets_per_project: int = 3,
) -> TailorSelection:
    baseline = select_local(
        profile,
        job,
        parsed_jd,
        max_bullets_per_exp=max_bullets_per_exp,
        max_projects=max_projects,
        max_bullets_per_project=max_bullets_per_project,
    )
    if llm is None or llm.is_local:
        return baseline

    valid_idx = profile.index_all()
    catalog = {
        "summaries": [{"id": s.id, "text": s.text, "tags": s.tags} for s in profile.basics.summaries],
        "skills": [{"id": s.id, "name": s.name, "aliases": s.aliases} for s in profile.skills],
        "experience": [
            {
                "id": e.id,
                "company": e.company,
                "role": e.role,
                "bullets": [{"id": b.id, "text": b.text, "tags": b.tags} for b in e.bullets],
            }
            for e in profile.experience
        ],
        "projects": [
            {
                "id": p.id,
                "name": p.name,
                "tech": p.tech,
                "description": p.description,
                "bullets": [{"id": b.id, "text": b.text, "tags": b.tags} for b in p.bullets],
            }
            for p in profile.projects
        ],
    }

    system_prompt = (
        "You are a strict, zero-hallucination resume selector. "
        "Select and rank ONLY existing IDs from the provided master profile catalog to match the JD. "
        "NEVER invent new IDs, skills, metrics, or bullet text. "
        "Return strict JSON with keys: "
        "summary_id (string or null), "
        "selected_experience (list of {experience_id, score, rationale, bullet_ids}), "
        "selected_projects (list of {project_id, score, rationale, bullet_ids}), "
        "selected_skill_ids (list of string), "
        "gaps (list of {requirement, category, reason})."
    )
    user_prompt = (
        f"Parsed JD:\n{parsed_jd.model_dump_json(indent=2)}\n\n"
        f"Constraints: up to {max_bullets_per_exp} bullets per experience, "
        f"up to {max_projects} projects with up to {max_bullets_per_project} bullets each.\n\n"
        f"Master Profile Catalog:\n{catalog}"
    )

    try:
        data = llm.complete_json(system_prompt, user_prompt)
    except Exception:
        return baseline

    rejected: list[str] = []

    def check_id(candidate_id: str, expected_kind: str) -> bool:
        entry = valid_idx.get(candidate_id)
        if entry and entry[0] == expected_kind:
            return True
        rejected.append(candidate_id)
        return False

    summary_id = data.get("summary_id")
    if summary_id and not check_id(str(summary_id), "summary"):
        summary_id = baseline.summary_id

    sel_exp: list[SelectedExperience] = []
    for item in data.get("selected_experience") or []:
        eid = str(item.get("experience_id") or "")
        if not check_id(eid, "experience"):
            continue
        valid_bullets = [
            str(bid)
            for bid in (item.get("bullet_ids") or [])
            if check_id(str(bid), "experience_bullet")
        ][:max_bullets_per_exp]
        sel_exp.append(
            SelectedExperience(
                experience_id=eid,
                score=float(item.get("score") or 0.0),
                rationale=str(item.get("rationale") or ""),
                bullet_ids=valid_bullets,
            )
        )

    sel_proj: list[SelectedProject] = []
    for item in data.get("selected_projects") or []:
        pid = str(item.get("project_id") or "")
        if not check_id(pid, "project"):
            continue
        valid_bullets = [
            str(bid)
            for bid in (item.get("bullet_ids") or [])
            if check_id(str(bid), "project_bullet")
        ][:max_bullets_per_project]
        sel_proj.append(
            SelectedProject(
                project_id=pid,
                score=float(item.get("score") or 0.0),
                rationale=str(item.get("rationale") or ""),
                bullet_ids=valid_bullets,
            )
        )
    sel_proj = sel_proj[:max_projects]

    sel_skills = [
        str(sid)
        for sid in (data.get("selected_skill_ids") or [])
        if check_id(str(sid), "skill")
    ]

    if not sel_exp:
        sel_exp = baseline.selected_experience
    if not sel_proj:
        sel_proj = baseline.selected_projects
    if not sel_skills:
        sel_skills = baseline.selected_skill_ids

    llm_gaps: list[GapItem] = []
    for g in data.get("gaps") or []:
        req = str(g.get("requirement") or "").strip()
        if not req:
            continue
        cat = str(g.get("category") or "must_have")
        if cat not in ("must_have", "nice_to_have", "keyword"):
            cat = "must_have"
        llm_gaps.append(GapItem(requirement=req, category=cat, reason=str(g.get("reason") or GapItem(requirement=req).reason)))

    return TailorSelection(
        job_id=job.id,
        summary_id=summary_id,
        selected_experience=sel_exp,
        selected_projects=sel_proj,
        selected_skill_ids=sel_skills,
        selected_achievement_ids=baseline.selected_achievement_ids,
        matched_requirements=baseline.matched_requirements,
        gaps=llm_gaps or baseline.gaps,
        provider=llm.provider,
        rejected_ids=list(dict.fromkeys(rejected)),
    )


def quick_score_job(profile: MasterProfile, job: JobPosting) -> float:
    """Cheap deterministic 0–100 relevance score for pre-ranking search results."""
    parsed = parse_jd_local(job, profile=profile)
    sel = select_local(profile, job, parsed)
    total_reqs = len(parsed.must_have_skills) + len(parsed.nice_to_have_skills)
    if total_reqs == 0:
        return round(min(40.0, sum(e.score for e in sel.selected_experience)), 1)
    matched = len(sel.matched_requirements)
    ratio = matched / total_reqs
    return round(min(100.0, ratio * 100.0), 1)
