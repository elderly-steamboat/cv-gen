#!/usr/bin/env python3
"""Render a RenderCV-format profile YAML into a two-column "serif" style PDF.

Layout: large serif name + title, contact block top-right, main column
(About / Experience / Projects) with a right sidebar (Skills, Education,
Certifications, Open source, Links). Uses Typst via the `typst` Python package
that ships with RenderCV.

Usage: python render_serif.py data/<profile>.yaml [output.pdf] [--style serif|blue]
"""

import os
import re
import sys
from datetime import date

import rendercv_fonts
import typst
from ruamel.yaml import YAML

MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN",
          "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
BOLD_RE = re.compile(r"\*\*(.+?)\*\*")


def s(text):
    """Typst string literal (no markup parsing)."""
    return '"' + str(text).replace("\\", "\\\\").replace('"', '\\"') + '"'


def inline(text):
    """Convert markdown **bold** and [links](url) to a Typst content expression."""
    text = str(text)
    parts, pos = [], 0
    for m in BOLD_RE.finditer(text):
        if m.start() > pos:
            parts.extend(_links(text[pos:m.start()]))
        parts.append("strong[" + "".join("#" + p for p in _links(m.group(1))) + "]")
        pos = m.end()
    if pos < len(text):
        parts.extend(_links(text[pos:]))
    return "[" + "".join("#" + p for p in parts) + "]"


def _links(text):
    out, pos = [], 0
    for m in LINK_RE.finditer(text):
        if m.start() > pos:
            out.append(s(text[pos:m.start()]))
        out.append(f"link({s(m.group(2))})[#{s(m.group(1))}]")
        pos = m.end()
    if pos < len(text):
        out.append(s(text[pos:]))
    return out


def fmt_date(value):
    if value is None:
        return ""
    v = str(value)
    if v.lower() == "present":
        return "PRESENT"
    if re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", v):
        y, m = v.split("-")[:2]
        return f"{MONTHS[int(m) - 1]} {y}"
    return v


def date_range(entry):
    start, end = entry.get("start_date"), entry.get("end_date")
    if start and not end:
        end = "present"
    if not start:
        return fmt_date(entry.get("date")) if entry.get("date") else ""
    return f"{fmt_date(start)} – {fmt_date(end)}"


def bullets(items):
    if not items:
        return ""
    body = "".join(f"  [#{inline(h)}],\n" for h in items)
    return f"#list(\n{body})\n"


def build(cv, style="serif"):
    sec = cv.get("sections", {})
    socials = {x["label"]: x["details"] for x in sec.get("socials", [])}
    main, side = [], []

    # ---------- main column ----------
    # Units are ("head", code) or ("body", code). Page 1 shares the width with
    # the sidebar; units that don't fit there continue full-width on page 2+.
    def H(code):
        main.append(("head", code))

    def B(code):
        main.append(("body", code))

    def bullet_units(items):
        for h in items or []:
            B(bullets([h]))

    summary = sec.get("summary") or sec.get("about")
    if summary:
        H('#label-head("Summary")')
        for para in summary:
            B(f"#par[#{inline(para)}]\n#v(4pt)")

    if sec.get("experience"):
        first = min(str(e.get("start_date"))[:4] for e in sec["experience"])
        years = date.today().year - int(first)
        H('#label-head("Experience")' if style == "blue" else f'#label-head("Experience · {years}+ years")')
        for e in sec["experience"]:
            loc = f" · {e['location'].upper()}" if e.get("location") else ""
            head = "#entry-head" if e.get("highlights") else "#entry-compact"
            code = (f'{head}([#strong({s(e["company"])})], [#emph({s(e["position"])})], '
                    f'{s(date_range(e) + loc)})')
            (H if e.get("highlights") else B)(code)
            bullet_units(e.get("highlights"))

    if sec.get("projects"):
        H('#label-head("Projects")')
        for p in sec["projects"]:
            head = f'#project-head({inline(p["name"])}, {s(date_range(p))})\n'
            summ = f'#par[#{inline(p["summary"])}]\n#v(2pt)' if p.get("summary") else ""
            H(head + summ)
            bullet_units(p.get("highlights"))

    if sec.get("earlier projects"):
        H('#label-head("Earlier Projects")')
        if len(sec["earlier projects"]) > 1:
            bullet_units(sec["earlier projects"])
        else:
            B(f'#par[#{inline(sec["earlier projects"][0])}]')

    if sec.get("other live apps"):
        H('#label-head("Other Live Apps")')
        for para in sec["other live apps"]:
            B(f"#par[#{inline(para)}]")

    extras = [f'**{x["label"]}:** {x["details"]}' for x in sec.get("personal tech endeavours", [])]
    if sec.get("selected articles"):
        H('#label-head("Articles & Open Source")' if extras else '#label-head("Selected Articles")')
        bullet_units(sec["selected articles"] + extras)
    elif extras:
        H('#label-head("Beyond Work")')
        bullet_units(extras)

    # ---------- sidebar ----------
    if sec.get("skills"):
        side.append('#side-head("Skills")')
        for sk in sec["skills"]:
            side.append(f'#side-item({s(sk["label"])}, {inline(sk["details"])})')

    if sec.get("education"):
        side.append('#side-head("Education")')
        for ed in sec["education"]:
            side.append(
                f'#side-item({s(ed["institution"])}, [#{s(ed.get("degree", ""))}, '
                f'#{s(ed.get("area", ""))} \\ #text(fill: muted, size: 7.5pt)[#{s(date_range(ed))}]])')

    if sec.get("certifications"):
        side.append('#side-head("Certifications")')
        for c in sec["certifications"]:
            if c.get("details"):
                side.append(f'#side-item-inline({inline(c["label"])}, {inline(c["details"])})')
            else:
                side.append(f'#block(below: 6pt, text(size: 7.8pt, font: sans, weight: "bold", {inline(c["label"])}))')


    extra = [(k, v) for k, v in socials.items() if k not in ("Email", "LinkedIn", "GitHub")]
    if extra:
        side.append('#side-head("Links")')
        for k, v in extra:
            side.append(f'#side-item({s(k)}, {inline(v)})')

    # ---------- header contact block ----------
    contact = []
    if cv.get("phone"):
        contact.append(f'#strong({s(cv["phone"])})')
    for key in ("Email", "LinkedIn", "GitHub"):
        if key in socials:
            contact.append(f"#strong({inline(socials[key])})")
    contact_block = " \\\n".join(contact)

    def render(k):
        rest = main[k:]
        rest_code = ""
        if rest:
            rest_code = "#pagebreak(weak: true)\n" + "\n\n".join(c for _, c in rest)
        return TEMPLATE.format(
            prelude=STYLES[style],
            name=s(cv["name"]),
            title=s(cv.get("title", "")),
            location=(f'#text(font: sans, size: 8.3pt, fill: black, {s(" · " + cv["location"])})' if cv.get("location") else ""),
            contact=contact_block,
            main="\n\n".join(c for _, c in main[:k]),
            side="\n\n".join(side),
            rest=rest_code,
            footer_name=s(cv["name"]),
        )

    return render, main


_RULE_HEAD = """
#let label-head(t) = block(above: 11pt, below: 6pt, grid(columns: (auto, 1fr), column-gutter: 6pt, align: horizon,
  text(font: sans, weight: "bold", size: 10.5pt, fill: accent, t), line(length: 100%, stroke: 0.5pt + accent)))
#let side-head(t) = block(above: 12pt, below: 6pt, grid(columns: (auto, 1fr), column-gutter: 6pt, align: horizon,
  text(font: sans, weight: "bold", size: 9.5pt, fill: accent, t), line(length: 100%, stroke: 0.5pt + accent)))
"""
_CAPS_HEAD = """
#let label-head(t) = block(above: 16pt, below: 8pt,
  text(font: sans, weight: "bold", size: 8.5pt, fill: accent, tracking: 0.4pt, upper(t)))
#let side-head(t) = block(above: 14pt, below: 6pt,
  text(font: sans, weight: "bold", size: 8.5pt, fill: accent, tracking: 0.4pt, upper(t)))
"""
STYLES = {
    # Google Docs "Serif"-like: Merriweather headings, blue caps labels.
    "serif": """#let serif = ("Merriweather", "XCharter")
#let sans = ("Open Sans",)
#let accent = rgb("#2079c7")
#let muted = rgb("#666666")
#let ink = rgb("#202124")
#let base-size = 8.8pt
#let name-size = 30pt
#let name-fill = black
""" + _CAPS_HEAD,
    # Matches the RenderCV freelance theme: Open Sans, #004f90, ruled headings.
    "blue": """#let serif = ("Open Sans",)
#let sans = ("Open Sans",)
#let accent = rgb("#004f90")
#let muted = rgb("#666666")
#let ink = rgb("#1a1a1a")
#let base-size = 8pt
#let name-size = 26pt
#let name-fill = accent
""" + _RULE_HEAD,
}


TEMPLATE = r"""
{prelude}

#set page(paper: "a4", margin: (x: 1.6cm, top: 1.4cm, bottom: 1.3cm),
  footer: context align(center, text(font: sans, size: 7pt, fill: muted)[
    #{footer_name} · Page #counter(page).display() of #counter(page).final().first()]))
#set text(font: serif, size: base-size, fill: ink, lang: "en")
#set par(leading: 0.62em, justify: false)
#set list(marker: text(font: sans, fill: muted, size: 9pt, baseline: -0.2pt)[•], indent: 6pt, body-indent: 6pt, spacing: 0.55em)
#show list: set block(above: 0.5em, below: 0.5em)
#show link: set text(fill: accent)

#let side-item(k, v) = block(below: 6pt, text(size: 8pt)[
  #text(font: sans, weight: "bold", size: 7.8pt, fill: black, k) \ #text(fill: muted, v)])
#let side-item-inline(k, v) = block(below: 6pt, text(size: 7.8pt)[
  #text(font: sans, weight: "bold", k) \ #text(fill: muted, size: 7.5pt, v)])
#let entry-head(company, role, dates) = block(above: 8pt, below: 4pt)[
  #text(size: 10.5pt, fill: black)[#company — #role] \
  #v(-3pt)
  #text(font: sans, size: 7.5pt, fill: muted, upper(dates))]
#let entry-compact(company, role, dates) = block(above: 6pt, below: 4pt)[
  #text(size: 9.5pt, fill: black)[#company — #role]
  #h(1fr) #text(font: sans, size: 7.2pt, fill: muted, upper(dates))]
#let project-head(name, dates) = block(above: 10pt, below: 4pt)[
  #show link: set text(fill: black)
  #text(size: 11.5pt, weight: "bold", fill: black, name)
  #if dates != "" [ \ #v(-3pt) #text(font: sans, size: 7.5pt, fill: muted, upper(dates))]]

// ---------- header ----------
#grid(columns: (1fr, 5.4cm), column-gutter: 0.9cm,
  [
    #text(size: name-size, weight: "bold", fill: name-fill, {name})
    #v(-4pt)
    #text(size: 10pt, fill: black, {title}){location}
  ],
  align(left, text(font: sans, size: 8.3pt, fill: black)[
    {contact}
  ]),
)
#v(6pt)

// ---------- body ----------
#grid(columns: (1fr, 5.4cm), column-gutter: 0.9cm,
  [
{main}
  ],
  [
{side}
  ],
)
{rest}
"""


def main():
    args = sys.argv[1:]
    style = "serif"
    if "--style" in args:
        i = args.index("--style")
        style = args[i + 1]
        del args[i:i + 2]
    if not args or style not in STYLES:
        sys.exit("Usage: python render_serif.py data/<profile>.yaml [output.pdf] [--style serif|blue]")
    src = args[0]
    data = YAML(typ="safe").load(open(src, encoding="utf-8"))
    cv = data["cv"]
    out = args[1] if len(args) > 1 else os.path.join(
        "profiles", cv["name"].replace(" ", "_") + "_CV.pdf")
    render, units = build(cv, style)
    typ_path = os.path.splitext(out)[0] + ".typ"
    font_root = os.path.dirname(rendercv_fonts.__file__)
    font_paths = [os.path.join(font_root, d) for d in os.listdir(font_root)
                  if os.path.isdir(os.path.join(font_root, d)) and not d.startswith("_")]
    extra = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
    if os.path.isdir(extra):
        font_paths.insert(0, extra)

    def pages(src):
        with open(typ_path, "w", encoding="utf-8") as f:
            f.write(src)
        pdf = typst.compile(typ_path, font_paths=font_paths)
        return len(re.findall(rb"/Type\s*/Page(?![s\w])", pdf))

    # Largest k such that header + two-column block (units[:k] + sidebar) fits on page 1.
    lo, hi = 0, len(units)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        test = render(mid).split("#pagebreak(weak: true)")[0]
        if pages(test) <= 1:
            lo = mid
        else:
            hi = mid - 1
    k = lo
    if k == 0 and units:
        sys.exit("Sidebar is taller than page 1; shorten the sidebar sections (skills, certifications, links).")
    while 0 < k < len(units) and units[k - 1][0] == "head":
        k -= 1  # don't leave a heading orphaned at the bottom of page 1
    with open(typ_path, "w", encoding="utf-8") as f:
        f.write(render(k))
    typst.compile(typ_path, output=out, font_paths=font_paths)
    os.remove(typ_path)
    print(f"Rendered {out}")


if __name__ == "__main__":
    main()
