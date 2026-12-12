"""Rebuilds demo/samples.json and demo/images/ from the training bills.

Level 1 comes from data/train_output/level1.csv. The usage and billing history tables were transcribed by hand
from the bill images; statistics and validation warnings are computed with the same code the live app uses.

    cd backend && python demo/build_samples.py
"""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from billdecoder.images import prepare_image  # noqa: E402
from billdecoder.qa import history_stats  # noqa: E402
from billdecoder.validate import validate_level1  # noqa: E402


def months(start: str, units: list[float]) -> list[dict]:
    y, m = int(start[:4]), int(start[5:])
    out = []
    for u in units:
        out.append({"month": f"{y:04d}-{m:02d}", "units": u})
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def bh(rows):  # (month, billed, paid)
    return [{"month": a, "billed_amount": b, "payment": c} for a, b, c in rows]


SAMPLES = {
    "IESCO_0004": ("jpg", {
        "usage_history": months("2025-09", [20, 163, 148, 102, 105, 116, 104, 133, 176, 197, 110, 47]),
        "billing_history": bh([("2025-09", 215, 215), ("2025-10", 1930, 1930), ("2025-11", 1971, 1971),
                               ("2025-12", 1357, 1357), ("2026-01", 1415, 1415), ("2026-02", 2016, 2016),
                               ("2026-03", 2665, 2665), ("2026-04", 3130, 3130), ("2026-05", 3634, 3634),
                               ("2026-06", 894, 3600), ("2026-07", 566, 0), ("2026-08", 3198, 3198)]),
        "current_month_in_history": None,
        "messages": None}),
    "KESC_0004": ("png", {
        "usage_history": months("2025-06", [943, 637, 665, 555, 522, 143, 121, 114, 131, 187, 298, 599, 901]),
        "billing_history": bh([("2026-03", 13564.05, 29351), ("2026-04", 18957.94, 27914), ("2026-05", 32842.35, 3531)]),
        "current_month_in_history": "2026-06",
        "messages": "FCA of XWDISCOs is also being charged to KE consumers as part of Uniform FCA starting from the month of Jun 25."}),
    "KESC_0008": ("png", {
        "usage_history": months("2025-04", [141, 138, 197, 239, 203, 176, 173, 187, 124, 96, 88, 115, 151]),
        "billing_history": bh([("2026-01", 2780.55, 2780), ("2026-02", 2782.51, 2783), ("2026-03", 2577.31, 2577)]),
        "current_month_in_history": "2026-04",
        "messages": "FCA of XWDISCOs is also being charged to KE consumers as part of Uniform FCA starting from the month of Jun 25."}),
}

out_dir = Path(__file__).parent
(out_dir / "images").mkdir(exist_ok=True)
level1 = {r["bill_id"]: json.loads(r["json"]) for r in csv.DictReader(open(ROOT / "data/train_output/level1.csv"))}
result = []
for name, (ext, ctx) in SAMPLES.items():
    l1 = level1[name]
    jpeg, _ = prepare_image((ROOT / f"data/train/bills/{name}.{ext}").read_bytes())
    (out_dir / "images" / f"{name}.jpg").write_bytes(jpeg)
    result.append({"filename": f"Sample_{name}.jpg", "image": f"{name}.jpg", "level1": l1,
                   "issues": validate_level1(l1), "context": ctx, "stats": history_stats(l1, ctx)})
(out_dir / "samples.json").write_text(json.dumps(result, indent=1, ensure_ascii=False))
print("wrote", len(result), "samples")
