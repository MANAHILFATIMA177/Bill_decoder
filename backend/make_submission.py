"""Build and VERIFY the final upload ZIP: output/ + source/ (+ demo/ if present).

Run from the project root (the folder that contains source/ and output/):
    python backend/make_submission.py

The repository is split into backend/ and frontend/ (for deployment); the challenge wants a single
source/ folder, so the ZIP maps backend/* -> source/* and frontend/* -> source/frontend/*.

Refuses to build when it finds a likely API key, a .env file, a placeholder-less .env.example,
missing/invalid CSVs, or a ZIP over the size limit. You can only submit once, so it is strict.
"""
import csv
import json
import os
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
from billdecoder.normalize import FIELDS  # noqa: E402

SKIP_DIRS = {".venv", "venv", "__pycache__", ".pytest_cache", ".cache", ".idea", ".git",
             "node_modules", "dist", "app_data"}
SKIP_FILES = {".env"}
SOURCE_ROOTS = {"backend": "source", "frontend": "source/frontend"}  # repo folder -> folder inside the ZIP
MAX_MB = 15
EXPECTED_BILLS, EXPECTED_QUESTIONS = 10, 12
BINARY = {".png", ".jpg", ".jpeg", ".webp", ".woff", ".woff2", ".mp4", ".mov", ".webm", ".zip"}
SECRET_PATTERNS = [re.compile(p) for p in (
    r"AIza[0-9A-Za-z_\-]{30,}", r"AQ\.[0-9A-Za-z_\-]{30,}", r"sk-ant-[0-9A-Za-z_\-]{20,}",
    r"sk-[0-9A-Za-z_\-]{30,}")]


def fail(msg: str):
    sys.exit(f"\nSTOPPED: {msg}")


def check_files():
    for need in ("output/level1.csv", "output/level2.csv", "README.md", ".env.example",
                 "backend/requirements.txt", "frontend/package.json"):
        if not (ROOT / need).exists():
            fail(f"missing required file: {need}")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    if "AI usage" not in readme or not re.search(r"Python 3\.\d+", readme):
        fail("README must contain an 'AI usage' section and state the Python version.")


def check_csvs(strict_counts: bool):
    with open(ROOT / "output/level1.csv", newline="", encoding="utf-8") as f:
        r1 = list(csv.DictReader(f))
    with open(ROOT / "output/level2.csv", newline="", encoding="utf-8") as f:
        r2 = list(csv.DictReader(f))
    if strict_counts and (len(r1) != EXPECTED_BILLS or len(r2) != EXPECTED_BILLS * EXPECTED_QUESTIONS):
        fail(f"expected {EXPECTED_BILLS} rows in level1.csv and {EXPECTED_BILLS * EXPECTED_QUESTIONS} in "
             f"level2.csv, found {len(r1)} and {len(r2)}. Did you run on the TEST bills? "
             "(--skip-count-check to override)")
    for i, r in enumerate(r1, 2):
        if not (r.get("json") or "").strip():
            fail(f"level1.csv line {i} ({r.get('bill_id')}): empty json")
        try:
            data = json.loads(r["json"])
        except json.JSONDecodeError as e:
            fail(f"level1.csv line {i} ({r['bill_id']}): invalid JSON ({e})")
        missing = [k for k in FIELDS if k not in data]
        if missing:
            fail(f"level1.csv {r['bill_id']}: missing fields {missing}")
    for i, r in enumerate(r2, 2):
        if not (r.get("answer") or "").strip():
            fail(f"level2.csv line {i} ({r.get('bill_id')} {r.get('question_id')}): empty answer")
    print(f"CSV check passed: {len(r1)} Level 1 rows, {len(r2)} Level 2 rows, no empty cells.")


def arcname(p: Path) -> str:
    rel = p.relative_to(ROOT).as_posix()
    if rel in ("README.md", ".env.example"):
        return f"source/{rel}"
    top, _, rest = rel.partition("/")
    return f"{SOURCE_ROOTS[top]}/{rest}" if top in SOURCE_ROOTS else rel


def included_files():
    for top in ("output", "backend", "frontend", "demo"):
        base = ROOT / top
        if not base.exists():
            continue
        for dp, dns, fns in os.walk(base):
            dns[:] = [d for d in dns if d not in SKIP_DIRS]
            for f in fns:
                if f in SKIP_FILES or f.endswith(".pyc"):
                    continue
                yield Path(dp) / f
    for extra in ("README.md", ".env.example"):
        yield ROOT / extra


def check_secrets(files):
    example = ROOT / ".env.example"
    m = re.search(r"^API_KEY=(.*)$", example.read_text(encoding="utf-8"), re.M)
    if m and m.group(1).strip() not in ("", "your-api-key-here"):
        fail(".env.example has a real-looking API_KEY value. Replace it with: API_KEY=your-api-key-here")
    for p in files:
        if p.suffix.lower() in BINARY:
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        for pat in SECRET_PATTERNS:
            if pat.search(text):
                fail(f"possible API key found in {p.relative_to(ROOT)}")


def main():
    strict = "--skip-count-check" not in sys.argv
    check_files()
    check_csvs(strict)
    files = list(included_files())
    check_secrets(files)
    out = ROOT / "submission.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, arcname(p))
    size = out.stat().st_size / 1e6
    with zipfile.ZipFile(out) as z:
        names = z.namelist()
    assert not any(n.endswith(".env") for n in names), "ZIP contains .env!"
    print("\n".join(sorted(names)))
    print(f"\nWrote {out} ({size:.1f} MB, {len(names)} files)")
    if size > MAX_MB:
        fail(f"ZIP is {size:.1f} MB, over the {MAX_MB} MB limit (shrink or remove the demo video).")
    print("Now open the ZIP and check it before uploading. You only get one submission.")


if __name__ == "__main__":
    main()
