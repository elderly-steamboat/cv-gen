"""Proofread a rendered CV PDF: page count, fallback fonts, leftover markdown and common typos.

Usage: python tools/validate.py file.pdf [more.pdf ...]
"""
import re
import sys

import pymupdf as fitz


def check(path, expected_pages=2):
    d = fitz.open(path)
    fonts = sorted({x[3].split("+")[-1] for p in d for x in p.get_fonts()})
    links = sum(1 for p in d for l in p.get_links() if l.get("uri"))
    text = "\n".join(p.get_text() for p in d)
    problems = []
    if expected_pages and len(d) != expected_pages:
        problems.append(f"page count is {len(d)}, expected {expected_pages}")
    if any("LastResort" in x or "Libertinus" in x for x in fonts):
        problems.append("a fallback font is used (some glyph is missing)")
    if "**" in text or "](" in text:
        problems.append("leftover markdown (** or ]( ) in the text")
    if "�" in text:
        problems.append("replacement character in the text")
    flat = re.sub(r"\s*\n\s*", " ", text)
    for pat, name in [(r"(?<=\S)  (?=\S)", "double space"), (r" ,", "space before comma"),
                      (r"(?<!\.)\.\.(?!\.)", "double period"), (r"\b(\w+) \1\b", "repeated word")]:
        for m in re.finditer(pat, flat):
            if name == "repeated word" and m.group(1).isdigit():
                continue
            problems.append(f"{name}: …{flat[max(0, m.start() - 25):m.end() + 25]}…")
    return {"pages": len(d), "fonts": fonts, "links": links, "problems": problems}


if __name__ == "__main__":
    ok = True
    for f in sys.argv[1:]:
        r = check(f)
        print(f"{f}: {r['pages']} pages, fonts={r['fonts']}, links={r['links']}")
        for pr in r["problems"]:
            ok = False
            print("  PROBLEM:", pr)
    print("ALL CLEAN" if ok else "ISSUES FOUND")
    sys.exit(0 if ok else 1)
