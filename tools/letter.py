"""Render a plain-text cover letter (.md) into a one-page PDF in the CV's serif style.

Usage: python tools/letter.py letter.md output.pdf

Expected layout of the .md file:
  line 1: name
  line 2: title line
  line 3: contact line, items separated by " · "
  then paragraphs separated by blank lines. A paragraph starting with "Re:" is bolded.
  "Hiring Team\nCompany" and "Sincerely,\nName" blocks are kept on separate lines.
"""
import os
import sys
from datetime import date

import rendercv_fonts
import typst

LINKS = {
    "mdibrahimhassan@gmail.com": "mailto:mdibrahimhassan@gmail.com",
    "linkedin.com/in/mdibrahimhassan": "https://www.linkedin.com/in/mdibrahimhassan/",
    "github.com/Ibrahimhass": "https://github.com/Ibrahimhass",
}
ACCENT = "#2079c7"


def s(t):
    return '"' + t.replace("\\", "\\\\").replace('"', '\\"') + '"'


def main(src, out):
    lines = open(src, encoding="utf-8").read().strip().split("\n")
    name, title, contact = lines[0], lines[1], lines[2]
    paras = [p.strip() for p in "\n".join(lines[3:]).strip().split("\n\n") if p.strip()]

    parts = []
    for c in (x.strip() for x in contact.split("·")):
        parts.append(f"link({s(LINKS[c])})[#text({s(c)})]" if c in LINKS else f"text({s(c)})")
    contact_t = "#(" + ", ".join(parts) + ").join([  ·  ])"

    blocks = []
    for p in paras:
        rows = [r.strip() for r in p.split("\n")]
        if p.startswith("Re:"):
            blocks.append(f'#text(weight: "bold")[#{s(" ".join(rows))}]')
        elif rows[0].startswith("Sincerely"):
            rest = " ".join(rows[1:]) or name
            blocks.append(f'#v(6pt)\n#{s(rows[0])} \\ #v(14pt) #text(weight: "bold")[#{s(rest)}]')
        elif len(rows) > 1 and rows[0] == "Hiring Team":
            blocks.append(" \\ ".join(f"#{s(r)}" for r in rows))
        else:
            blocks.append(f'#par(justify: true)[#{s(" ".join(rows))}]')

    today = date.today().strftime("%-d %B %Y")
    doc = f'''
#set page(paper: "a4", margin: (x: 2.2cm, top: 2cm, bottom: 2cm))
#set text(font: "XCharter", size: 11pt)
#set par(leading: 0.7em, spacing: 1.1em)
#show link: set text(fill: rgb("{ACCENT}"))
#text(size: 26pt, weight: "bold")[#{s(name)}] \\
#v(-2pt)
#text(size: 12pt, fill: rgb("{ACCENT}"))[#{s(title)}]
#v(2pt)
#text(size: 8.6pt, font: "Open Sans")[{contact_t}]
#v(4pt)
#line(length: 100%, stroke: 0.6pt + rgb("{ACCENT}"))
#v(10pt)
#{s(today)}

''' + "\n\n".join(blocks)

    root = os.path.dirname(rendercv_fonts.__file__)
    fonts = [os.path.join(root, d) for d in os.listdir(root) if os.path.isdir(os.path.join(root, d))]
    tmp = out + ".typ"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(doc)
    try:
        typst.compile(tmp, output=out, font_paths=fonts)
    finally:
        os.remove(tmp)
    print("Rendered", out)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
