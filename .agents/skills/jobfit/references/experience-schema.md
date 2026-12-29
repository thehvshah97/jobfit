# `experience.yaml` Schema Reference

Quick reference for authoring and validating a master experience bank for `jobfit`. Every `id` across the entire file must be **globally unique**.

## Top-Level Sections

```yaml
basics:
  name: "Full Name"            # required
  email: "you@example.com"     # required
  phone: ""
  location: ""
  linkedin: ""
  github: ""
  portfolio: ""
  summaries:
    - id: sum_backend          # unique ID
      label: "Backend / Cloud"
      tags: ["backend", "aws"]
      text: "Factual summary grounded in real experience."

skills:
  - id: sk_python              # unique ID
    name: "Python"             # required
    category: "Languages"      # grouping label on rendered resume
    aliases: ["py"]            # optional exact synonyms (never add unowned skills)

experience:
  - id: exp_company            # unique ID
    company: "Company"         # required
    role: "Software Engineer"  # required
    location: "City, Country"
    start_date: "Jan 2024"
    end_date: "Present"
    bullets:
      - id: exp_company_b1     # unique ID
        text: "Verbatim impact bullet with real metrics."
        tags: ["backend", "performance"]
        skills: ["sk_python"]  # references skill IDs
        metrics: ["40%"]       # exact metrics appearing in text

projects:
  - id: proj_example           # unique ID
    name: "Project Name"       # required
    url: "https://github.com/user/repo"
    date: "Dec 2026"
    description: "One-line factual summary."
    tech: ["Python", "FastAPI"]
    tags: ["api", "backend"]
    bullets:
      - id: proj_example_b1    # unique ID
        text: "Verbatim project bullet."
        tags: ["api"]
        skills: ["sk_python"]
        metrics: []

education:
  - id: edu_degree             # unique ID
    institution: "University"  # required
    degree: "M.S., Computer Science"
    location: "City"
    start_date: ""
    end_date: "May 2024"
    details:
      - "GPA: 3.9/4.0"
      - "Coursework: ..."

achievements:
  - id: cert_example           # unique ID
    text: "Certification: Name"
    tags: ["certification"]
    skills: []
```

## Grounding Rules

- Copy dates, degrees, GPAs, metrics, and project facts verbatim from user-provided sources (resume, portfolio, READMEs).
- Only put skills in `skills:` that are explicitly present in the user's resume, roles, or projects.
- Do not fabricate `aliases:` that widen a skill into a different technology (e.g., do not alias `Docker` to `Kubernetes`).
- Run `jobfit validate experience.yaml` after every edit.
