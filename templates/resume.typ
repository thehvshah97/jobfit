// ATS-friendly single-column resume template for jobfit
// Compile with: typst compile templates/resume.typ output.pdf --input data=resume_data.json

#let data = json(sys.inputs.at("data"))

#set page(
  paper: "a4",
  margin: (x: 0.55in, y: 0.5in),
)
#set text(
  font: ("Helvetica", "Arial", "Liberation Sans", "DejaVu Sans"),
  size: 9.5pt,
  fill: rgb("#111111"),
)
#set par(leading: 0.52em, spacing: 0.45em)

#let section-heading(title) = {
  v(0.65em)
  text(size: 10pt, weight: "bold", tracking: 0.6pt, upper(title))
  v(-0.45em)
  line(length: 100%, stroke: 0.6pt + rgb("#333333"))
  v(0.25em)
}

// Header
#align(center)[
  #text(size: 18pt, weight: "bold")[#data.basics.name]
  #v(0.2em)
  #let contact_items = (
    data.basics.at("location", default: ""),
    data.basics.at("email", default: ""),
    data.basics.at("phone", default: ""),
    data.basics.at("linkedin", default: ""),
    data.basics.at("github", default: ""),
    data.basics.at("portfolio", default: ""),
  ).filter(it => it != "")
  #text(size: 8.8pt, fill: rgb("#333333"))[#contact_items.join("  |  ")]
]

// Summary
#if data.at("summary", default: "") != "" [
  #section-heading("Summary")
  #data.summary
]

// Skills
#if data.skills.len() > 0 [
  #section-heading("Skills")
  #for group in data.skills [
    *#group.category:* #group.items.join(", ") \
  ]
]

// Experience
#if data.experience.len() > 0 [
  #section-heading("Experience")
  #for exp in data.experience [
    #grid(
      columns: (1fr, auto),
      [*#exp.role* — #exp.company],
      [#text(size: 8.8pt, fill: rgb("#333333"))[#exp.start_date – #exp.end_date]],
    )
    #if exp.at("location", default: "") != "" [
      #text(size: 8.5pt, style: "italic", fill: rgb("#555555"))[#exp.location]
    ]
    #for bullet in exp.bullets [
      - #bullet
    ]
    #v(0.25em)
  ]
]

// Projects
#if data.projects.len() > 0 [
  #section-heading("Projects")
  #for proj in data.projects [
    #grid(
      columns: (1fr, auto),
      [*#proj.name* #if proj.tech.len() > 0 [— #text(size: 8.8pt, fill: rgb("#444444"))[#proj.tech.join(", ")]]],
      [#text(size: 8.8pt, fill: rgb("#333333"))[#proj.at("date", default: "")]],
    )
    #if proj.at("url", default: "") != "" [
      #text(size: 8.3pt, fill: rgb("#1d4ed8"))[#proj.url]
    ]
    #for bullet in proj.bullets [
      - #bullet
    ]
    #v(0.22em)
  ]
]

// Education
#if data.education.len() > 0 [
  #section-heading("Education")
  #for edu in data.education [
    #grid(
      columns: (1fr, auto),
      [*#edu.degree* — #edu.institution],
      [#text(size: 8.8pt, fill: rgb("#333333"))[#edu.start_date – #edu.end_date]],
    )
    #if edu.details.len() > 0 [
      #text(size: 8.8pt, fill: rgb("#333333"))[#edu.details.join("  •  ")]
    ]
    #v(0.2em)
  ]
]

// Achievements
#if data.achievements.len() > 0 [
  #section-heading("Achievements")
  #for item in data.achievements [
    - #item
  ]
]
