// LaTeX-style ATS-friendly single-column resume template for jobfit (US Letter, New Computer Modern)
// Compile with: typst compile --root <root> templates/resume.typ output.pdf --input data=/path/to/resume_data.json

#let data = json(sys.inputs.at("data"))

#set page(
  paper: "us-letter",
  margin: (x: 0.45in, y: 0.42in),
)
#set text(
  font: ("New Computer Modern", "Latin Modern Roman", "Times New Roman"),
  size: 9pt,
  fill: rgb("#000000"),
)
#set par(leading: 0.46em, spacing: 0.35em)
#set list(
  marker: text(size: 5.5pt, baseline: -1pt)[•],
  indent: 0.85em,
  body-indent: 0.45em,
  spacing: 0.32em,
)

#let section-heading(title) = {
  v(0.55em)
  text(size: 11pt, weight: "bold")[#smallcaps(title)]
  v(-0.42em)
  line(length: 100%, stroke: 0.55pt + rgb("#000000"))
  v(0.22em)
}

#let clean-url(url) = {
  url.replace("https://", "").replace("http://", "").replace("www.", "")
}

// Header
#align(center)[
  #text(size: 19pt, weight: "bold")[#data.basics.name]
  #v(0.18em)
  #let contact_items = ()
  #if data.basics.at("phone", default: "") != "" {
    contact_items.push([#data.basics.phone])
  }
  #if data.basics.at("email", default: "") != "" {
    contact_items.push([#link("mailto:" + data.basics.email)[#text(fill: rgb("#0000ee"))[#data.basics.email]]])
  }
  #if data.basics.at("linkedin", default: "") != "" {
    contact_items.push([#link(data.basics.linkedin)[#text(fill: rgb("#0000ee"))[#clean-url(data.basics.linkedin)]]])
  }
  #if data.basics.at("github", default: "") != "" {
    contact_items.push([#link(data.basics.github)[#text(fill: rgb("#0000ee"))[#clean-url(data.basics.github)]]])
  }
  #text(size: 9.2pt)[#contact_items.join([ #h(0.22em)|#h(0.22em) ])]
]

// Professional Experience
#if data.experience.len() > 0 [
  #section-heading("Professional Experience")
  #for exp in data.experience [
    #let heading-left = if exp.at("location", default: "") != "" {
      exp.company + ", " + exp.location
    } else {
      exp.company
    }
    #grid(
      columns: (1fr, auto),
      align: (left, right),
      row-gutter: 0.36em,
      [*#text(size: 9.5pt)[#heading-left]*],
      [*#text(size: 9pt)[#exp.start_date – #exp.end_date]*],
      ..if exp.at("roles", default: ()).len() > 0 {
        exp.roles.map(r => (
          [#text(weight: "bold", style: "italic")[#r.role]],
          [*#text(size: 8.8pt)[#r.start_date – #r.end_date]*],
        )).flatten()
      } else {
        ([#text(weight: "bold", style: "italic")[#exp.role]], [])
      },
    )
    #v(0.18em)
    #for bullet in exp.bullets [
      - #bullet
    ]
    #v(0.28em)
  ]
]

// Projects
#if data.projects.len() > 0 [
  #section-heading("Projects")
  #for proj in data.projects [
    #let title-node = if proj.at("url", default: "") != "" {
      link(proj.url)[*#proj.name*]
    } else {
      [*#proj.name*]
    }
    #let tech-str = if proj.tech.len() > 0 { " [" + proj.tech.join(", ") + "]" } else { "" }
    #grid(
      columns: (1fr, auto),
      [#title-node#tech-str],
      [*#proj.at("date", default: "")*],
    )
    #v(0.14em)
    #for bullet in proj.bullets [
      - #bullet
    ]
    #v(0.24em)
  ]
]

// Education
#if data.education.len() > 0 [
  #section-heading("Education")
  #for edu in data.education [
    #let date-str = if edu.at("start_date", default: "") != "" {
      edu.start_date + " – " + edu.end_date
    } else {
      edu.end_date
    }
    #let inst-str = if edu.at("location", default: "") != "" {
      edu.institution + ", " + edu.location
    } else {
      edu.institution
    }
    #let score-str = edu.details.find(d => d.starts-with("GPA:") or d.starts-with("CGPA:"))
    #let other-details = edu.details.filter(d => not (d.starts-with("GPA:") or d.starts-with("CGPA:")))
    #grid(
      columns: (1fr, auto),
      align: (left, right),
      row-gutter: 0.36em,
      [*#text(size: 9.5pt)[#edu.degree]*],
      [*#date-str*],
      [#text(style: "italic")[#inst-str]],
      [#text(style: "italic")[#if score-str != none [#score-str]]],
    )
    #for detail in other-details [
      #if detail.starts-with("Coursework:") [
        #v(0.1em)
        *Coursework:* #detail.slice("Coursework:".len()).trim()
      ] else [
        #detail
      ]
    ]
    #v(0.24em)
  ]
]

// Technical Skills (+ Certifications inline, matching LaTeX layout)
#if data.skills.len() > 0 or data.achievements.len() > 0 [
  #section-heading("Technical Skills")
  #for group in data.skills [
    *#group.category:* #group.items.join(", ") \
  ]
  #if data.achievements.len() > 0 [
    #let certs = data.achievements.map(a => if a.starts-with("Certification:") { a.slice("Certification:".len()).trim() } else { a })
    *Certifications:* #certs.join(", ")
  ]
]
