"""Parse a JobPosting into structured requirements (deterministic local + optional LLM)."""

from __future__ import annotations

import re

from jobfit.engine.llm import LLMClient
from jobfit.models import JobPosting, MasterProfile, ParsedJD
from jobfit.sources.contacts import extract_explicit_emails, extract_poster_name

# Common technical & engineering skill vocabulary for deterministic offline extraction.
COMMON_SKILLS = [
    "python", "java", "go", "golang", "rust", "c++", "c#", "typescript", "javascript",
    "node.js", "nodejs", "react", "next.js", "vue", "angular", "django", "flask", "fastapi",
    "spring boot", "express", "graphql", "grpc", "rest api", "rest", "microservices",
    "postgresql", "postgres", "mysql", "mongodb", "redis", "elasticsearch", "cassandra",
    "dynamodb", "sqlite", "kafka", "rabbitmq", "celery", "airflow", "spark", "hadoop",
    "snowflake", "bigquery", "dbt", "docker", "kubernetes", "k8s", "helm", "terraform",
    "ansible", "aws", "gcp", "azure", "ci/cd", "github actions", "jenkins", "linux",
    "nginx", "prometheus", "grafana", "opentelemetry", "datadog", "sentry",
    "pytorch", "tensorflow", "scikit-learn", "pandas", "numpy", "llm", "rag", "langchain",
    "nlp", "computer vision", "mlops", "sql", "nosql", "git", "agile", "system design",
    "distributed systems", "unit testing", "pytest", "jest", "playwright", "cypress",
    "oauth", "jwt", "rbac", "websockets", "sse", "stripe", "razorpay", "payments",
    "fintech", "android", "ios", "swift", "kotlin", "flutter", "react native", "tailwind",
    "html", "css", "figma", "data structures", "algorithms",
]

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "will", "your", "have", "are",
    "our", "you", "not", "all", "can", "into", "more", "about", "who", "team", "work",
    "working", "experience", "years", "year", "strong", "ability", "skills", "skill",
    "role", "company", "build", "building", "using", "across", "within", "good", "plus",
    "preferred", "required", "requirements", "responsibilities", "must", "nice", "have",
    "should", "able", "like", "such", "other", "well", "great", "help", "join", "looking",
    "including", "knowledge", "understanding", "familiarity", "proficiency", "hands",
    "degree", "computer", "science", "engineering", "software", "engineer", "developer",
    "backend", "frontend", "fullstack", "full", "stack", "senior", "junior", "staff",
    "lead", "based", "india", "bengaluru", "bangalore", "mumbai", "hyderabad", "pune",
    "delhi", "remote", "hybrid", "location", "apply", "please", "send", "email",
}


def _find_term_display(raw_text: str, term: str) -> str | None:
    t = term.lower().strip()
    if not t:
        return None
    escaped = re.escape(t)
    prefix = r"(?<![a-z0-9])" if t[0].isalnum() else ""
    suffix = r"(?![a-z0-9])" if t[-1].isalnum() else ""
    match = re.search(f"{prefix}{escaped}{suffix}", raw_text, flags=re.IGNORECASE)
    return match.group(0) if match else None


def _split_sections(text: str) -> tuple[str, str]:
    """Heuristically split JD text into (must_have_text, nice_to_have_text)."""
    nice_match = re.search(
        r"\b(nice to have|good to have|bonus|preferred qualifications|preferred skills|plus)\b",
        text,
        flags=re.IGNORECASE,
    )
    if not nice_match:
        return text, ""
    return text[: nice_match.start()], text[nice_match.start() :]


def _build_skill_vocab(profile: MasterProfile | None) -> list[str]:
    vocab: list[str] = list(COMMON_SKILLS)
    seen = {v.lower() for v in vocab}
    if profile:
        for sk in profile.skills:
            for candidate in [sk.name, *sk.aliases]:
                norm = candidate.lower().strip()
                if norm and norm not in seen:
                    vocab.append(candidate)
                    seen.add(norm)
    # Sort longer phrases first so "spring boot" / "react native" match cleanly
    return sorted(vocab, key=len, reverse=True)


def parse_jd_local(job: JobPosting, profile: MasterProfile | None = None) -> ParsedJD:
    raw = job.description or ""
    must_text, nice_text = _split_sections(raw)

    vocab = _build_skill_vocab(profile)
    must_skills: list[str] = []
    nice_skills: list[str] = []
    seen_low: set[str] = set()

    for term in vocab:
        tl = term.lower()
        canonical = "go" if tl == "golang" else ("kubernetes" if tl == "k8s" else ("postgresql" if tl == "postgres" else ("node.js" if tl == "nodejs" else tl)))
        if canonical in seen_low:
            continue
        must_hit = _find_term_display(must_text, term)
        if must_hit:
            must_skills.append(must_hit)
            seen_low.add(canonical)
        elif nice_text:
            nice_hit = _find_term_display(nice_text, term)
            if nice_hit:
                nice_skills.append(nice_hit)
                seen_low.add(canonical)

    # Extract top bullet lines as responsibilities
    responsibilities: list[str] = []
    for line in raw.splitlines():
        stripped = line.strip()
        if re.match(r"^[-*•]\s+", stripped) and len(stripped) > 20:
            responsibilities.append(re.sub(r"^[-*•]\s+", "", stripped)[:220])
        if len(responsibilities) >= 8:
            break

    # Simple domain keywords (most frequent informative words not already in skills)
    tokens = [
        t
        for t in re.findall(r"\b[a-z][a-z0-9+#.-]{2,20}\b", raw.lower())
        if t not in STOPWORDS and t not in seen_low
    ]
    counts: dict[str, int] = {}
    for tok in tokens:
        counts[tok] = counts.get(tok, 0) + 1
    domain_keywords = [w for w, c in sorted(counts.items(), key=lambda x: (-x[1], x[0])) if c >= 2][:12]

    return ParsedJD(
        title=job.title,
        company=job.company,
        location=job.location,
        apply_url=job.best_apply_url,
        must_have_skills=must_skills,
        nice_to_have_skills=nice_skills,
        domain_keywords=domain_keywords,
        responsibilities=responsibilities,
        explicit_emails=extract_explicit_emails(raw),
        poster_name=job.poster_name or extract_poster_name(raw),
        raw_text=raw,
    )


def parse_jd(
    job: JobPosting,
    profile: MasterProfile | None = None,
    llm: LLMClient | None = None,
) -> ParsedJD:
    base = parse_jd_local(job, profile=profile)
    if llm is None or llm.is_local:
        return base

    system_prompt = (
        "You extract structured facts from a job description. "
        "Do NOT invent skills or contact info. Return strict JSON with keys: "
        "title, company, location, must_have_skills, nice_to_have_skills, "
        "domain_keywords, responsibilities."
    )
    user_prompt = (
        f"Job Title: {job.title}\n"
        f"Company: {job.company}\n"
        f"Location: {job.location}\n\n"
        f"Description:\n{job.description[:12000]}"
    )
    try:
        data = llm.complete_json(system_prompt, user_prompt)
    except Exception:
        return base

    def _str_list(key: str, fallback: list[str]) -> list[str]:
        val = data.get(key)
        if not isinstance(val, list):
            return fallback
        return [str(x).strip() for x in val if str(x).strip()]

    return ParsedJD(
        title=str(data.get("title") or base.title).strip(),
        company=str(data.get("company") or base.company).strip(),
        location=str(data.get("location") or base.location).strip(),
        apply_url=job.best_apply_url,
        must_have_skills=_str_list("must_have_skills", base.must_have_skills),
        nice_to_have_skills=_str_list("nice_to_have_skills", base.nice_to_have_skills),
        domain_keywords=_str_list("domain_keywords", base.domain_keywords),
        responsibilities=_str_list("responsibilities", base.responsibilities),
        # Always keep regex-extracted verbatim emails/poster name so none are hallucinated.
        explicit_emails=base.explicit_emails,
        poster_name=base.poster_name,
        raw_text=job.description or "",
    )
