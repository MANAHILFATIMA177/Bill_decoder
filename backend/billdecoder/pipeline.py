import csv
import hashlib
import json
import logging
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import prompts
from .extract import extract_level1, is_empty
from .images import load_image
from .normalize import empty_level1
from .questions import QUESTIONS
from .qa import NO_ANSWER, answer_questions, extract_context

log = logging.getLogger(__name__)
EXTS = (".png", ".jpg", ".jpeg", ".webp")

SAMPLE_QUESTIONS = QUESTIONS


def find_bill(bills_dir: Path, bill_id: str) -> Path | None:
    for ext in EXTS:
        for cand in (bills_dir / f"{bill_id}{ext}", bills_dir / f"{bill_id}{ext.upper()}"):
            if cand.exists():
                return cand
    return None


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, quoting=csv.QUOTE_MINIMAL)
        w.writeheader()
        w.writerows(rows)


def make_templates(bills_dir: Path):
    ids = sorted(p.stem for p in bills_dir.iterdir() if p.suffix.lower() in EXTS)
    l1 = [{"bill_id": b, "json": ""} for b in ids]
    l2 = [{"bill_id": b, "question_id": f"Q{i+1}", "question": q, "answer": ""}
          for b in ids for i, q in enumerate(SAMPLE_QUESTIONS)]
    return l1, l2


def align_to_images(bills_dir: Path, l1_rows: list[dict], l2_rows: list[dict]):
    """Build rows for the bill images that really exist, reusing the template's questions.

    Used when the supplied templates list more bill ids than there are images: every question
    (Q1..Qn) from the template is asked about each real image, under its real bill id.
    """
    ids = sorted(p.stem for p in bills_dir.iterdir() if p.suffix.lower() in EXTS)
    questions = list(dict.fromkeys((r["question_id"], r["question"]) for r in l2_rows))
    new_l1 = [{"bill_id": b, "json": ""} for b in ids]
    new_l2 = [{"bill_id": b, "question_id": qid, "question": q, "answer": ""}
              for b in ids for qid, q in questions]
    return new_l1, new_l2


def _cache_load(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def process_bill(llm, bill_id: str, bills_dir: Path, questions: list[dict],
                 cache_dir: Path, model: str) -> tuple[dict, dict]:
    """Returns (level1_json, {question_id: answer}). Resumable via per-bill cache."""
    cache_file = cache_dir / f"{bill_id}.json"
    cache = _cache_load(cache_file)
    tag = f"{model}|{prompts.VERSION}"  # a new model OR new prompts invalidate cached results
    if cache.get("model") != tag:
        cache = {"model": tag}
    qhash = hashlib.md5(json.dumps(questions).encode()).hexdigest()

    path = find_bill(bills_dir, bill_id)
    if path is None:
        log.error("%s: image not found in %s", bill_id, bills_dir)
        return empty_level1(bill_id), {q["question_id"]: NO_ANSWER for q in questions}
    image = load_image(str(path))

    if "level1" not in cache or is_empty(cache["level1"]):  # failed results are never trusted
        cache["level1"] = extract_level1(llm, image, bill_id)
        cache_dir.mkdir(parents=True, exist_ok=True)
        if not is_empty(cache["level1"]):
            cache_file.write_text(json.dumps(cache), encoding="utf-8")
    if cache.get("qhash") != qhash or "answers" not in cache:
        ctx = cache.get("context") or extract_context(llm, image)
        cache["context"] = ctx
        cache["answers"] = answer_questions(llm, image, cache["level1"], ctx, questions)
        cache["qhash"] = qhash
        cache_file.write_text(json.dumps(cache), encoding="utf-8")
    log.info("done %s", bill_id)
    return cache["level1"], cache["answers"]


def run(llm, bills_dir: Path, l1_rows: list[dict], l2_rows: list[dict], out_dir: Path,
        cache_dir: Path, model: str, workers: int = 2) -> None:
    by_bill: dict[str, list[dict]] = {}
    for r in l2_rows:
        by_bill.setdefault(r["bill_id"], []).append(r)
    ids = list(dict.fromkeys([r["bill_id"] for r in l1_rows] + list(by_bill)))
    missing = [b for b in ids if find_bill(bills_dir, b) is None]
    if missing:
        log.warning("%d of %d bill ids have no image in %s (e.g. %s). If you only have some of the "
                    "images, re-run with --use-available-images.", len(missing), len(ids),
                    bills_dir, ", ".join(missing[:3]))

    def job(bid):
        try:
            return bid, process_bill(llm, bid, bills_dir, by_bill.get(bid, []), cache_dir, model)
        except Exception as e:  # one bad bill must not sink the run
            log.exception("%s failed: %s", bid, e)
            return bid, (empty_level1(bid), {})

    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        results = dict(ex.map(job, ids))

    for r in l1_rows:
        r["json"] = json.dumps(results[r["bill_id"]][0], separators=(",", ":"), ensure_ascii=False)
    for r in l2_rows:
        r["answer"] = results[r["bill_id"]][1].get(r["question_id"]) or NO_ANSWER
    write_csv(out_dir / "level1.csv", ["bill_id", "json"], l1_rows)
    write_csv(out_dir / "level2.csv", ["bill_id", "question_id", "question", "answer"], l2_rows)
    log.info("wrote %s and %s", out_dir / "level1.csv", out_dir / "level2.csv")