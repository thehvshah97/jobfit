// Clean single-column cover letter template for jobfit
// Compile with: typst compile --root <root> templates/cover_letter.typ output.pdf --input data=/path/to/cover_letter_data.json

#let data = json(sys.inputs.at("data"))

#set page(
  paper: "us-letter",
  margin: (x: 0.75in, y: 0.75in),
)
#set text(
  font: ("New Computer Modern", "Latin Modern Roman", "Times New Roman"),
  size: 10pt,
  fill: rgb("#111111"),
)
#set par(leading: 0.55em, spacing: 0.9em)
#set list(
  marker: text(size: 6pt, baseline: -1pt)[•],
  indent: 1em,
  body-indent: 0.5em,
  spacing: 0.4em,
)

#let clean-url(url) = {
  url.replace("https://", "").replace("http://", "").replace("www.", "")
}

#text(size: 17pt, weight: "bold")[#data.basics.name] \
#let contact_items = (
  data.basics.at("phone", default: ""),
  data.basics.at("email", default: ""),
  if data.basics.at("linkedin", default: "") != "" { clean-url(data.basics.linkedin) } else { "" },
  if data.basics.at("github", default: "") != "" { clean-url(data.basics.github) } else { "" },
).filter(it => it != "")
#text(size: 9pt, fill: rgb("#333333"))[#contact_items.join("  |  ")]

#v(0.3em)
#line(length: 100%, stroke: 0.55pt + rgb("#000000"))
#v(0.6em)

#text(size: 9.5pt, fill: rgb("#333333"))[#data.date] \
#if data.company != "" [*#data.company* \ ]
#if data.subject != "" [*Subject:* #data.subject]

#v(0.6em)
#data.salutation

#for p in data.paragraphs {
  let lines = p.split("\n")
  let has_bullets = lines.any(ln => ln.starts-with("- "))
  if has_bullets {
    for ln in lines {
      if ln.starts-with("- ") {
        list.item(ln.slice(2))
      } else if ln.trim() != "" {
        par(ln)
      }
    }
  } else {
    par(p)
  }
}

#v(0.5em)
#data.signoff \
*#data.basics.name*
