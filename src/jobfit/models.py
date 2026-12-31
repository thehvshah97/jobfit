"""Strict Pydantic schemas for the master experience bank, jobs, tailoring, and verification."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


# ---------------------------------------------------------------------------
# Master experience bank (user-supplied ground truth)
# ---------------------------------------------------------------------------


class SummaryVariant(BaseModel):
    id: str = Field(..., min_length=1)
    label: str = ""
    text: str = Field(..., min_length=1)
    tags: list[str] = Field(default_factory=list)


class Basics(BaseModel):
    name: str = Field(..., min_length=1)
    email: str = Field(..., min_length=1)
    phone: str = ""
    location: str = ""
    linkedin: str = ""
    github: str = ""
    portfolio: str = ""
    summaries: list[SummaryVariant] = Field(default_factory=list)


class SkillItem(BaseModel):
    id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    category: str = "General"
    aliases: list[str] = Field(default_factory=list)


class BulletItem(BaseModel):
    id: str = Field(..., min_length=1)
    text: str = Field(..., min_length=1)
    tags: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    metrics: list[str] = Field(default_factory=list)


class RolePeriod(BaseModel):
    role: str = Field(..., min_length=1)
    start_date: str = ""
    end_date: str = "Present"


class ExperienceItem(BaseModel):
    id: str = Field(..., min_length=1)
    company: str = Field(..., min_length=1)
    role: str = Field(..., min_length=1)
    location: str = ""
    start_date: str = ""
    end_date: str = "Present"
    roles: list[RolePeriod] = Field(default_factory=list)
    bullets: list[BulletItem] = Field(default_factory=list)


class ProjectItem(BaseModel):
    id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    url: str = ""
    date: str = ""
    description: str = ""
    tech: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    bullets: list[BulletItem] = Field(default_factory=list)


class EducationItem(BaseModel):
    id: str = Field(..., min_length=1)
    institution: str = Field(..., min_length=1)
    degree: str = Field(..., min_length=1)
    location: str = ""
    start_date: str = ""
    end_date: str = ""
    details: list[str] = Field(default_factory=list)


class MasterProfile(BaseModel):
    basics: Basics
    skills: list[SkillItem] = Field(default_factory=list)
    experience: list[ExperienceItem] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)
    education: list[EducationItem] = Field(default_factory=list)
    achievements: list[BulletItem] = Field(default_factory=list)

    @model_validator(mode="after")
    def ensure_unique_ids(self) -> "MasterProfile":
        seen: dict[str, str] = {}

        def register(item_id: str, kind: str) -> None:
            if item_id in seen:
                raise ValueError(
                    f"Duplicate ID '{item_id}' found in {kind} (already used in {seen[item_id]})."
                )
            seen[item_id] = kind

        for s in self.basics.summaries:
            register(s.id, "basics.summaries")
        for sk in self.skills:
            register(sk.id, "skills")
        for exp in self.experience:
            register(exp.id, "experience")
            for b in exp.bullets:
                register(b.id, f"experience[{exp.id}].bullets")
        for proj in self.projects:
            register(proj.id, "projects")
            for b in proj.bullets:
                register(b.id, f"projects[{proj.id}].bullets")
        for edu in self.education:
            register(edu.id, "education")
        for ach in self.achievements:
            register(ach.id, "achievements")
        return self

    def index_all(self) -> dict[str, tuple[str, object]]:
        """Map every ID in the profile to (kind, model)."""
        idx: dict[str, tuple[str, object]] = {}
        for s in self.basics.summaries:
            idx[s.id] = ("summary", s)
        for sk in self.skills:
            idx[sk.id] = ("skill", sk)
        for exp in self.experience:
            idx[exp.id] = ("experience", exp)
            for b in exp.bullets:
                idx[b.id] = ("experience_bullet", b)
        for proj in self.projects:
            idx[proj.id] = ("project", proj)
            for b in proj.bullets:
                idx[b.id] = ("project_bullet", b)
        for edu in self.education:
            idx[edu.id] = ("education", edu)
        for ach in self.achievements:
            idx[ach.id] = ("achievement", ach)
        return idx

    def all_skill_ids(self) -> set[str]:
        return {s.id for s in self.skills}

    def skill_text_map(self) -> dict[str, str]:
        return {s.id: s.name for s in self.skills}

    def text_for_ids(self, ids: list[str]) -> list[str]:
        idx = self.index_all()
        texts: list[str] = []
        for item_id in ids:
            entry = idx.get(item_id)
            if not entry:
                continue
            kind, obj = entry
            if kind in ("summary", "experience_bullet", "project_bullet", "achievement"):
                texts.append(obj.text)
            elif kind == "skill":
                texts.append(obj.name)
            elif kind == "experience":
                texts.append(f"{obj.role} at {obj.company}")
            elif kind == "project":
                texts.append(f"{obj.name} {obj.description} {' '.join(obj.tech)}".strip())
            elif kind == "education":
                texts.append(f"{obj.degree} at {obj.institution}")
        return texts


# ---------------------------------------------------------------------------
# Company watchlist & job postings
# ---------------------------------------------------------------------------


class CompanyTarget(BaseModel):
    name: str = Field(..., min_length=1)
    ats: Literal["greenhouse", "lever", "ashby"]
    board: str = Field(..., min_length=1)
    domain: str = ""


class CompaniesConfig(BaseModel):
    companies: list[CompanyTarget] = Field(default_factory=list)


class ContactInfo(BaseModel):
    value: str
    kind: Literal["email", "url"] = "email"
    source: Literal["jd_text", "manual", "hunter"] = "jd_text"
    status: Literal["verbatim", "verified", "accept_all", "risky", "unknown", "not_found"] = (
        "verbatim"
    )
    confidence: int | None = None
    note: str = ""


class JobPosting(BaseModel):
    id: str = Field(..., min_length=1)
    source: str
    title: str
    company: str
    location: str = ""
    url: str = ""
    apply_url: str = ""
    posted_at: datetime | None = None
    description: str = ""
    salary: str = ""
    poster_name: str = ""
    company_domain: str = ""
    contacts: list[ContactInfo] = Field(default_factory=list)
    pre_score: float | None = None

    @property
    def best_apply_url(self) -> str:
        return self.apply_url or self.url


# ---------------------------------------------------------------------------
# Parsed JD, selection, drafts, verification
# ---------------------------------------------------------------------------


class ParsedJD(BaseModel):
    title: str = ""
    company: str = ""
    location: str = ""
    apply_url: str = ""
    must_have_skills: list[str] = Field(default_factory=list)
    nice_to_have_skills: list[str] = Field(default_factory=list)
    domain_keywords: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    explicit_emails: list[str] = Field(default_factory=list)
    poster_name: str = ""
    raw_text: str = ""


class SelectedExperience(BaseModel):
    experience_id: str
    score: float = 0.0
    rationale: str = ""
    bullet_ids: list[str] = Field(default_factory=list)


class SelectedProject(BaseModel):
    project_id: str
    score: float = 0.0
    rationale: str = ""
    bullet_ids: list[str] = Field(default_factory=list)


class RequirementMatch(BaseModel):
    requirement: str
    supported_by_ids: list[str] = Field(default_factory=list)


class GapItem(BaseModel):
    requirement: str
    category: Literal["must_have", "nice_to_have", "keyword"] = "must_have"
    reason: str = "Not found in master experience bank; omitted to prevent hallucination."


class TailorSelection(BaseModel):
    job_id: str
    summary_id: str | None = None
    selected_experience: list[SelectedExperience] = Field(default_factory=list)
    selected_projects: list[SelectedProject] = Field(default_factory=list)
    selected_skill_ids: list[str] = Field(default_factory=list)
    selected_achievement_ids: list[str] = Field(default_factory=list)
    matched_requirements: list[RequirementMatch] = Field(default_factory=list)
    gaps: list[GapItem] = Field(default_factory=list)
    provider: str = "local"
    rejected_ids: list[str] = Field(default_factory=list)

    def all_selected_ids(self) -> list[str]:
        ids: list[str] = []
        if self.summary_id:
            ids.append(self.summary_id)
        for e in self.selected_experience:
            ids.append(e.experience_id)
            ids.extend(e.bullet_ids)
        for p in self.selected_projects:
            ids.append(p.project_id)
            ids.extend(p.bullet_ids)
        ids.extend(self.selected_skill_ids)
        ids.extend(self.selected_achievement_ids)
        return ids


class CoverLetterDraft(BaseModel):
    subject: str = ""
    salutation: str = "Dear Hiring Team,"
    paragraphs: list[str] = Field(default_factory=list)
    signoff: str = "Sincerely,"
    source_ids: list[str] = Field(default_factory=list)

    def full_text(self, candidate_name: str) -> str:
        body = "\n\n".join(p.strip() for p in self.paragraphs if p.strip())
        return f"{self.salutation}\n\n{body}\n\n{self.signoff}\n{candidate_name}"


class ColdEmailDraft(BaseModel):
    to: str = ""
    subject: str
    body: str
    source_ids: list[str] = Field(default_factory=list)
    note: str = ""


class VerificationReport(BaseModel):
    passed: bool
    unknown_ids: list[str] = Field(default_factory=list)
    unverified_numbers: list[str] = Field(default_factory=list)
    gap_terms_claimed: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    checked_cover_letter: bool = True
    checked_cold_email: bool = True


class TailoredBundle(BaseModel):
    job: JobPosting
    parsed_jd: ParsedJD
    selection: TailorSelection
    cover_letter: CoverLetterDraft
    cold_email: ColdEmailDraft
    verification: VerificationReport
