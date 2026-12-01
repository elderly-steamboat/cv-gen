"""Local CV studio: edit the profile YAML, render it to PDF, and run an ATS check.

Run with:  ./cv.sh app      (serves http://127.0.0.1:8000, local machine only)
"""
import shutil
import subprocess
import sys
import time
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel
from ruamel.yaml import YAML

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import ats  # noqa: E402
import validate  # noqa: E402

DATA = ROOT / "data"
PROFILES = ROOT / "profiles"
BACKUPS = ROOT / ".cv_backups"
MAX_UPLOAD = 15 * 1024 * 1024

# Known profiles -> (output PDF name, default style). Any other data/*.yaml gets profiles/<stem>.pdf.
KNOWN = {
    "ibrahim_freelance_profile.yaml": ("Md_Ibrahim_Hassan_CV.pdf", "serif"),
    "ibrahim_freelance_profile_detailed.yaml": ("Md_Ibrahim_Hassan_CV_Detailed.pdf", "blue"),
}

app = FastAPI(title="CV Studio")


def yaml_path(name: str) -> Path:
    """Resolve a YAML name to a file directly inside data/ (no path tricks)."""
    p = (DATA / name).resolve()
    if p.parent != DATA.resolve() or p.suffix not in (".yaml", ".yml") or not p.is_file():
        raise HTTPException(404, f"Unknown profile: {name}")
    return p


def pdf_for(name: str) -> tuple[Path, str]:
    out, style = KNOWN.get(name, (Path(name).stem + ".pdf", "serif"))
    return PROFILES / out, style


@app.get("/", response_class=HTMLResponse)
def index():
    return (Path(__file__).parent / "static" / "index.html").read_text(encoding="utf-8")


@app.get("/api/profiles")
def profiles():
    files = sorted(p.name for p in DATA.glob("*.yaml") if not p.name.startswith("config"))
    mine = [f for f in files if f in KNOWN] + [f for f in files if f not in KNOWN]
    return [{"name": f, "style": pdf_for(f)[1], "known": f in KNOWN} for f in mine]


@app.get("/api/yaml/{name}")
def get_yaml(name: str):
    return {"name": name, "content": yaml_path(name).read_text(encoding="utf-8")}


class SaveBody(BaseModel):
    content: str


@app.put("/api/yaml/{name}")
def save_yaml(name: str, body: SaveBody):
    p = yaml_path(name)
    try:
        YAML(typ="safe").load(body.content)
    except Exception as e:  # show the YAML error to the user, don't save
        raise HTTPException(400, f"YAML error, not saved:\n{e}")
    BACKUPS.mkdir(exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(p, BACKUPS / f"{p.stem}.{stamp}.yaml")
    p.write_text(body.content, encoding="utf-8")
    return {"saved": name, "backup": f".cv_backups/{p.stem}.{stamp}.yaml"}


class RenderBody(BaseModel):
    style: str | None = None


@app.post("/api/render/{name}")
def render(name: str, body: RenderBody):
    src = yaml_path(name)
    out, default_style = pdf_for(name)
    style = body.style or default_style
    if style not in ("serif", "blue"):
        raise HTTPException(400, "style must be serif or blue")
    r = subprocess.run(
        [sys.executable, str(ROOT / "render_serif.py"), str(src), str(out), "--style", style],
        cwd=ROOT, capture_output=True, text=True, timeout=180,
    )
    if r.returncode != 0:
        raise HTTPException(422, (r.stderr or r.stdout).strip()[-2000:] or "Render failed")
    v = validate.check(str(out))
    return {"pdf": f"/pdf/{out.name}?t={int(time.time())}", "file": f"profiles/{out.name}", **v}


@app.get("/pdf/{fname}")
def pdf(fname: str):
    p = (PROFILES / fname).resolve()
    if p.parent != PROFILES.resolve() or p.suffix != ".pdf" or not p.is_file():
        raise HTTPException(404)
    return FileResponse(p, media_type="application/pdf", headers={"Cache-Control": "no-store"})


@app.post("/api/ats/profile/{name}")
def ats_profile(name: str, job_description: str = Form("")):
    out, _ = pdf_for(name)
    if not out.is_file():
        raise HTTPException(404, "Render the PDF first.")
    return {"source": f"profiles/{out.name}", **ats.analyse(out.read_bytes(), job_description)}


@app.post("/api/ats/upload")
async def ats_upload(file: UploadFile = File(...), job_description: str = Form("")):
    data = await file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "File too large (max 15 MB).")
    if not data.startswith(b"%PDF"):
        raise HTTPException(400, "Please drop a PDF file.")
    try:
        result = ats.analyse(data, job_description)
    except Exception as e:
        raise HTTPException(400, f"Could not read this PDF: {e}")
    return {"source": file.filename, **result}
