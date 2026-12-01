# Md Ibrahim Hassan — CV

Source YAML in `data/`, rendered PDFs in `profiles/`. Everything runs through `cv.sh`:

```bash
./cv.sh setup      # one-time: create .venv (Python 3.12) and install deps
./cv.sh            # render short + detailed CVs, validate, open
./cv.sh short      # short CV only      (data/ibrahim_freelance_profile.yaml)
./cv.sh detailed   # detailed CV only   (data/ibrahim_freelance_profile_detailed.yaml)
./cv.sh letter     # cover letter       (profiles/Meridian_AI_Cover_Letter.md)
./cv.sh ats        # local ATS check on both CVs
./cv.sh check      # validate without re-rendering
./cv.sh app        # CV Studio web app at http://127.0.0.1:8000
```

- `render_serif.py` — YAML → PDF via Typst (`--style serif|blue`)
- `tools/` — validator, ATS checker, cover-letter renderer
- `app/` — FastAPI editor; saves back up to `.cv_backups/`
