// Clean single-column cover letter template for jobfit
// Compile with: typst compile templates/cover_letter.typ output.pdf --input data=cover_letter_data.json

#let data = json(sys.inputs.at("data"))

#set page(
  paper: "a4",
  margin: (x: 0.85in, y: 0.8in),
)
#set text(
  font: ("Helvetica", "Arial", "Liberation Sans", "DejaVu Sans"),
  size: 10pt,
  fill: rgb("#111111"),
)
#set par(leading: 0.6em, spacing: 1em)

#text(size: 16pt, weight: "bold")[#data.basics.name] \
#let contact_items = (
  data.basics.at("location", default: ""),
  data.basics.at("email", default: ""),
  data.basics.at("phone", default: ""),
  data.basics.at("linkedin", default: ""),
  data.basics.at("github", default: ""),
).filter(it => it != "")
#text(size: 9pt, fill: rgb("#444444"))[#contact_items.join("  |  ")]

#v(0.4em)
#line(length: 100%, stroke: 0.6pt + rgb("#333333"))
#v(0.8em)

#text(size: 9.5pt, fill: rgb("#444444"))[#data.date] \
#if data.company != "" [*#data.company* \ ]
#if data.subject != "" [*Subject:* #data.subject]

#v(0.6em)
#data.salutation

#for p in data.paragraphs [
  #p
]

#v(0.5em)
#data.signoff \
*#data.basics.name*
