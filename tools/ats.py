"""Local ATS-style check: parsing, sections, contact details and keyword coverage.

Usage: python tools/ats.py file.pdf [more.pdf ...]
Nothing is uploaded anywhere; this only reads the PDFs.
"""
import re
import sys

import pymupdf as fitz

KEYWORDS = {
    "swift": r"swift", "swiftui": r"swiftui", "uikit": r"uikit", "objective-c": r"objective-c",
    "kotlin": r"kotlin", "android": r"android", "ios": r"ios", "flutter": r"flutter", "dart": r"dart",
    "typescript": r"typescript", "javascript": r"javascript", "react": r"react",
    "react native": r"react native", "python": r"python", "rest api": r"rest apis?",
    "graphql": r"graphql", "ci/cd": r"ci/cd", "github actions": r"github actions",
    "unit testing": r"unit test\w*", "xctest": r"xctest", "swift testing": r"swift testing",
    "performance": r"performance", "offline": r"offline", "architecture": r"architecture",
    "mvvm": r"mvvm", "mvc": r"mvc", "combine": r"combine", "core data": r"core\s+data",
    "firebase": r"firebase", "aws": r"aws", "azure": r"azure", "agile/scrum": r"agile|scrum",
    "mentoring": r"mentor\w*", "leadership": r"led|lead\w*", "ai": r"ai", "claude": r"claude",
    "mcp": r"mcp", "app store": r"app store", "google play": r"google play",
    "spm": r"spm|swift package manager",
}
SECTIONS = ["summary", "experience", "skills", "education", "certifications", "projects"]
STOPWORDS = set("""a an the and or of to in for on with at by from as is are be will you your we our
our they their this that these those it its into about over under who what when where how why
all any each other more most some such no not only own same so than too very can just should now
experience years year work working team teams role skills ability strong plus etc using use used
including include includes across within new well good great must have has had will would
""".split())


def has(low, rx):
    return re.search(r"(?<![a-z0-9])(?:" + rx + r")(?![a-z0-9])", low) is not None


def jd_terms(jd):
    """Pull candidate keywords from a job description: known tech terms plus repeated words."""
    low = re.sub(r"\s+", " ", jd.lower())
    terms = [k for k, rx in KEYWORDS.items() if has(low, rx)]
    words = re.findall(r"[a-z][a-z0-9+#./-]{2,}", low)
    counts = {}
    for w in words:
        w = w.strip(".,/-")
        if w and w not in STOPWORDS and len(w) > 2:
            counts[w] = counts.get(w, 0) + 1
    extra = [w for w, c in sorted(counts.items(), key=lambda x: -x[1]) if c >= 2 and w not in terms][:25]
    return terms, extra


def analyse(pdf_bytes, job_description=""):
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    text = "\n".join(p.get_text() for p in doc)
    low = re.sub(r"\s+", " ", text.lower())
    words = len(text.split())
    images = sum(len(p.get_images()) for p in doc)

    contact = {
        "email": bool(re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text)),
        "phone": bool(re.search(r"\+?\d[\d\s()-]{8,}\d", text)),
        "linkedin": "linkedin.com/in/" in low,
        "location": bool(re.search(r"\b(india|remote|relocation|[a-z]+, [a-z]+)\b", low[:400])),
    }
    sections = {h: (h in low) for h in SECTIONS}

    if job_description.strip():
        terms, extra = jd_terms(job_description)
        pool = {t: KEYWORDS[t] for t in terms}
        pool.update({w: re.escape(w) for w in extra})
        mode = "job description"
    else:
        pool, mode = KEYWORDS, "generic senior mobile/frontend list"
    matched = [k for k, rx in pool.items() if has(low, rx)]
    missing = [k for k in pool if k not in matched]
    kw_pct = round(100 * len(matched) / len(pool)) if pool else 0

    checks = []

    def add(ok, label, tip=""):
        checks.append({"ok": ok, "label": label, "tip": "" if ok else tip})

    add(bool(text.strip()), "Has a real text layer", "PDF looks scanned; ATS can't read image-only CVs.")
    add(images == 0, f"No images ({images} found)", "Images and icons are ignored by ATS; keep key info as text.")
    add(1 <= len(doc) <= 2, f"Length {len(doc)} page(s)", "Aim for 1–2 pages.")
    add(400 <= words <= 1400, f"{words} words", "Very short CVs miss keywords; very long ones get skimmed.")
    for k, v in contact.items():
        add(v, f"Contact: {k}", f"Add your {k} to the header.")
    for k in ["summary", "experience", "skills", "education"]:
        add(sections[k], f"Section heading: {k.title()}", f"Add a clearly labelled '{k.title()}' section.")
    odd = sorted(set(re.findall(r"[�-]", text)))
    add(not odd, "No broken glyphs", "Some characters won't parse (icon fonts or missing glyphs).")

    structure_pct = round(100 * sum(c["ok"] for c in checks) / len(checks))
    score = round(0.4 * structure_pct + 0.6 * kw_pct)
    return {
        "score": score, "structure": structure_pct, "keywords_pct": kw_pct, "keyword_mode": mode,
        "pages": len(doc), "words": words, "matched": matched, "missing": missing, "checks": checks,
    }


if __name__ == "__main__":
    for f in sys.argv[1:]:
        r = analyse(open(f, "rb").read())
        print(f"\n=== {f}")
        print(f"estimated score {r['score']}/100 (structure {r['structure']}%, keywords {r['keywords_pct']}%)")
        print(f"pages {r['pages']} | words {r['words']}")
        for c in r["checks"]:
            print(("  ok   " if c["ok"] else "  FIX  ") + c["label"] + (f" — {c['tip']}" if c["tip"] else ""))
        print(f"keywords {len(r['matched'])}/{len(r['matched']) + len(r['missing'])}")
        print("missing:", ", ".join(r["missing"]) if r["missing"] else "none")
