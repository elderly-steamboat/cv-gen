#!/usr/bin/env bash
# Build, check and open Md Ibrahim Hassan's CVs and cover letter.
#
#   ./cv.sh setup      one-time: create .venv with Python 3.12 and install dependencies
#   ./cv.sh            render both CVs, validate them and open them (same as ./cv.sh all)
#   ./cv.sh short      render only the short CV
#   ./cv.sh detailed   render only the detailed CV
#   ./cv.sh letter     render the Meridian cover letter
#   ./cv.sh ats        run the local ATS check on both CVs
#   ./cv.sh check      validate both CVs without re-rendering
#   ./cv.sh app        start the CV Studio web app at http://127.0.0.1:8000
#
# Add --no-open to any render command to skip opening the PDFs.
set -euo pipefail
cd "$(dirname "$0")"

PY=".venv/bin/python"
SHORT_YAML="data/ibrahim_freelance_profile.yaml"
DETAILED_YAML="data/ibrahim_freelance_profile_detailed.yaml"
SHORT_PDF="profiles/Md_Ibrahim_Hassan_CV.pdf"
DETAILED_PDF="profiles/Md_Ibrahim_Hassan_CV_Detailed.pdf"
LETTER_MD="profiles/Meridian_AI_Cover_Letter.md"
LETTER_PDF="profiles/Md_Ibrahim_Hassan_Cover_Letter_Meridian.pdf"

OPEN=1
ARGS=()
for a in "$@"; do
  if [[ "$a" == "--no-open" ]]; then OPEN=0; else ARGS+=("$a"); fi
done
CMD="${ARGS[0]:-all}"

setup() {
  if command -v uv >/dev/null 2>&1; then
    uv venv --python 3.12 .venv
    uv pip install --python "$PY" -r requirements.txt -r tools/requirements-tools.txt
  elif command -v python3.12 >/dev/null 2>&1; then
    python3.12 -m venv .venv
    "$PY" -m pip install -q --upgrade pip
    "$PY" -m pip install -r requirements.txt -r tools/requirements-tools.txt
  else
    echo "Need either 'uv' or 'python3.12'. Install uv: curl -LsSf https://astral.sh/uv/install.sh | sh" >&2
    exit 1
  fi
  echo "Setup done. Now run: ./cv.sh"
}

need_venv() {
  if [[ ! -x "$PY" ]] || ! "$PY" -c "import rendercv_fonts, typst, pymupdf" 2>/dev/null; then
    echo "Environment missing or broken. Run: ./cv.sh setup" >&2
    exit 1
  fi
}

open_pdfs() { [[ $OPEN -eq 1 ]] && open "$@" || true; }

case "$CMD" in
  setup)
    setup ;;
  all)
    need_venv
    "$PY" render_serif.py "$SHORT_YAML" "$SHORT_PDF" --style serif
    "$PY" render_serif.py "$DETAILED_YAML" "$DETAILED_PDF" --style blue
    "$PY" -W ignore tools/validate.py "$SHORT_PDF" "$DETAILED_PDF"
    open_pdfs "$SHORT_PDF" "$DETAILED_PDF" ;;
  short)
    need_venv
    "$PY" render_serif.py "$SHORT_YAML" "$SHORT_PDF" --style serif
    "$PY" -W ignore tools/validate.py "$SHORT_PDF"
    open_pdfs "$SHORT_PDF" ;;
  detailed)
    need_venv
    "$PY" render_serif.py "$DETAILED_YAML" "$DETAILED_PDF" --style blue
    "$PY" -W ignore tools/validate.py "$DETAILED_PDF"
    open_pdfs "$DETAILED_PDF" ;;
  letter)
    need_venv
    "$PY" tools/letter.py "$LETTER_MD" "$LETTER_PDF"
    open_pdfs "$LETTER_PDF" ;;
  ats)
    need_venv
    "$PY" -W ignore tools/ats.py "$SHORT_PDF" "$DETAILED_PDF" ;;
  app)
    need_venv
    if ! "$PY" -c "import fastapi, uvicorn, multipart" 2>/dev/null; then
      echo "Web app dependencies missing. Run: ./cv.sh setup" >&2; exit 1
    fi
    [[ $OPEN -eq 1 ]] && (sleep 1.5 && open "http://127.0.0.1:8000") &
    echo "CV Studio running at http://127.0.0.1:8000  (Ctrl+C to stop)"
    "$PY" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 ;;
  check)
    need_venv
    "$PY" -W ignore tools/validate.py "$SHORT_PDF" "$DETAILED_PDF" ;;
  -h|--help|help)
    sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//' ;;
  *)
    echo "Unknown command: $CMD (try ./cv.sh help)" >&2
    exit 1 ;;
esac
