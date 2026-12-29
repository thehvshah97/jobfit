"""Grounded cover letter and cold email/DM draft generators (zero hallucination)."""

from __future__ import annotations

from jobfit.engine.llm import LLMClient
from jobfit.models import (
    ColdEmailDraft,
    CoverLetterDraft,
    JobPosting,
    MasterProfile,
    ParsedJD,
    TailorSelection,
)


def _selected_facts(profile: MasterProfile, selection: TailorSelection) -> tuple[list[str], list[str]]:
    """Return (source_ids, human_readable_bullet_snippets) strictly from selected items."""
    idx = profile.index_all()
    source_ids: list[str] = []
    snippets: list[str] = []

    for exp_sel in selection.selected_experience[:2]:
        exp_entry = idx.get(exp_sel.experience_id)
        if not exp_entry:
            continue
        exp = exp_entry[1]
        for bid in exp_sel.bullet_ids[:2]:
            b_entry = idx.get(bid)
            if not b_entry:
                continue
            b = b_entry[1]
            source_ids.append(bid)
            snippets.append(f"{b.text.rstrip('.')} ({exp.role} at {exp.company})")

    for proj_sel in selection.selected_projects[:1]:
        proj_entry = idx.get(proj_sel.project_id)
        if not proj_entry:
            continue
        proj = proj_entry[1]
        if proj_sel.bullet_ids:
            b_entry = idx.get(proj_sel.bullet_ids[0])
            if b_entry:
                b = b_entry[1]
                source_ids.append(proj_sel.bullet_ids[0])
                source_ids.append(proj.id)
                snippets.append(f"Project {proj.name}: {b.text.rstrip('.')}")

    return list(dict.fromkeys(source_ids)), snippets


def _local_cover_letter(
    profile: MasterProfile,
    job: JobPosting,
    parsed_jd: ParsedJD,
    selection: TailorSelection,
) -> CoverLetterDraft:
    role = parsed_jd.title or job.title
    company = parsed_jd.company or job.company
    idx = profile.index_all()

    matched_req_names = [m.requirement for m in selection.matched_requirements[:5]]
    source_ids, snippets = _selected_facts(profile, selection)

    greeting = f"Dear {parsed_jd.poster_name}," if parsed_jd.poster_name else "Dear Hiring Team,"

    p1 = (
        f"I am applying for the {role} role at {company}. "
        + (
            f"My background maps directly to several core requirements in your posting, including {', '.join(matched_req_names)}."
            if matched_req_names
            else "I am excited about the opportunity to contribute my engineering experience to your team."
        )
    )

    highlight_lines: list[str] = []
    for snip in snippets[:3]:
        highlight_lines.append(f"- {snip}.")
    p2 = "Selected highlights from my experience directly relevant to this role:\n" + "\n".join(highlight_lines) if highlight_lines else ""

    summary_text = ""
    if selection.summary_id and selection.summary_id in idx:
        summary_text = idx[selection.summary_id][1].text.strip()
        source_ids.append(selection.summary_id)

    p3 = (
        f"{summary_text} I would welcome the chance to discuss how this work aligns with what {company} is building."
        if summary_text
        else f"I would welcome the chance to discuss how my background aligns with what {company} is building."
    )

    paragraphs = [p for p in [p1, p2, p3] if p]

    return CoverLetterDraft(
        subject=f"Application: {role} — {profile.basics.name}",
        salutation=greeting,
        paragraphs=paragraphs,
        signoff="Sincerely,",
        source_ids=list(dict.fromkeys(source_ids)),
    )


def _local_cold_email(
    profile: MasterProfile,
    job: JobPosting,
    parsed_jd: ParsedJD,
    selection: TailorSelection,
) -> ColdEmailDraft:
    role = parsed_jd.title or job.title
    company = parsed_jd.company or job.company
    source_ids, snippets = _selected_facts(profile, selection)

    recipient_email = ""
    note = "No explicit email found in JD. Paste a recruiter/hiring manager name & domain into `jobfit enrich` or send via LinkedIn."
    for c in job.contacts:
        if c.kind == "email" and c.value:
            recipient_email = c.value
            note = f"Recipient sourced from {c.source} ({c.status}). Review before sending manually."
            break

    greeting = f"Hi {parsed_jd.poster_name.split()[0]}," if parsed_jd.poster_name else "Hi there,"
    top_points = "\n".join(f"- {s}." for s in snippets[:2])

    links = [x for x in [profile.basics.github, profile.basics.linkedin, profile.basics.portfolio] if x]
    link_line = f"Links: {' | '.join(links)}" if links else ""

    body_parts = [
        greeting,
        f"I recently came across the {role} opening at {company} and wanted to reach out directly.",
        f"A couple of relevant points from my background:\n{top_points}" if top_points else "",
        f"I have attached my tailored resume for this role. Would love to connect if there's a fit.",
        link_line,
        f"Best,\n{profile.basics.name}",
    ]

    return ColdEmailDraft(
        to=recipient_email,
        subject=f"{role} at {company} — {profile.basics.name}",
        body="\n\n".join(p for p in body_parts if p),
        source_ids=list(dict.fromkeys(source_ids)),
        note=note,
    )


def draft_cover_letter(
    profile: MasterProfile,
    job: JobPosting,
    parsed_jd: ParsedJD,
    selection: TailorSelection,
    llm: LLMClient | None = None,
) -> CoverLetterDraft:
    fallback = _local_cover_letter(profile, job, parsed_jd, selection)
    if llm is None or llm.is_local:
        return fallback

    selected_ids = selection.all_selected_ids()
    facts = [
        {"id": sid, "text": txt}
        for sid, txt in zip(selected_ids, profile.text_for_ids(selected_ids))
    ]
    gap_list = [g.requirement for g in selection.gaps]

    system_prompt = (
        "Write a concise, grounded, human-sounding cover letter using ONLY the provided factual items and JD metadata. "
        "STRICT ZERO-HALLUCINATION RULES:\n"
        "1. NEVER invent metrics, tools, years of experience, employers, degrees, or achievements.\n"
        "2. NEVER claim any skill listed in `gaps_to_avoid`.\n"
        "3. Every factual claim MUST come from `allowed_facts`.\n"
        "Return strict JSON with keys: subject, salutation, paragraphs (list of 3-4 strings), signoff, source_ids (list of IDs actually used)."
    )
    user_prompt = (
        f"Candidate: {profile.basics.name}\n"
        f"Target Role: {parsed_jd.title or job.title}\n"
        f"Company: {parsed_jd.company or job.company}\n"
        f"Poster Name (if known): {parsed_jd.poster_name}\n"
        f"gaps_to_avoid: {gap_list}\n"
        f"allowed_facts: {facts}\n"
    )
    try:
        data = llm.complete_json(system_prompt, user_prompt)
    except Exception:
        return fallback

    valid_idx = profile.index_all()
    raw_ids = [str(x) for x in (data.get("source_ids") or [])]
    valid_ids = [x for x in raw_ids if x in valid_idx]
    paragraphs = [str(p).strip() for p in (data.get("paragraphs") or []) if str(p).strip()]
    if not paragraphs:
        return fallback

    return CoverLetterDraft(
        subject=str(data.get("subject") or fallback.subject),
        salutation=str(data.get("salutation") or fallback.salutation),
        paragraphs=paragraphs,
        signoff=str(data.get("signoff") or "Sincerely,"),
        source_ids=valid_ids or fallback.source_ids,
    )


def draft_cold_email(
    profile: MasterProfile,
    job: JobPosting,
    parsed_jd: ParsedJD,
    selection: TailorSelection,
    llm: LLMClient | None = None,
) -> ColdEmailDraft:
    fallback = _local_cold_email(profile, job, parsed_jd, selection)
    if llm is None or llm.is_local:
        return fallback

    selected_ids = selection.all_selected_ids()
    facts = [
        {"id": sid, "text": txt}
        for sid, txt in zip(selected_ids, profile.text_for_ids(selected_ids))
    ]
    gap_list = [g.requirement for g in selection.gaps]

    system_prompt = (
        "Write a short (<120 words), direct cold email / LinkedIn DM draft for a recruiter or hiring manager. "
        "STRICT ZERO-HALLUCINATION RULES:\n"
        "1. Use ONLY facts present in `allowed_facts` and the target role/company.\n"
        "2. NEVER claim any skill in `gaps_to_avoid`.\n"
        "3. No fluff, no fake flattery.\n"
        "Return strict JSON with keys: subject, body, source_ids."
    )
    user_prompt = (
        f"Candidate: {profile.basics.name}\n"
        f"Role: {parsed_jd.title or job.title}\n"
        f"Company: {parsed_jd.company or job.company}\n"
        f"Poster Name: {parsed_jd.poster_name}\n"
        f"gaps_to_avoid: {gap_list}\n"
        f"allowed_facts: {facts}\n"
    )
    try:
        data = llm.complete_json(system_prompt, user_prompt)
    except Exception:
        return fallback

    body = str(data.get("body") or "").strip()
    if not body:
        return fallback
    valid_idx = profile.index_all()
    source_ids = [str(x) for x in (data.get("source_ids") or []) if str(x) in valid_idx]

    return ColdEmailDraft(
        to=fallback.to,
        subject=str(data.get("subject") or fallback.subject),
        body=body,
        source_ids=source_ids or fallback.source_ids,
        note=fallback.note,
    )
