"""End-to-end test with a fake LLM (no API calls)."""
import csv
import json
from pathlib import Path

from PIL import Image

from billdecoder.pipeline import make_templates, run
from billdecoder.questions import QUESTIONS


class FakeLLM:
    def complete_json(self, system, user, images=None, attempts=3):
        if "data-extraction engine" in system:
            return {"provider": "KE", "tariff": "A1-R", "bill_month": "APR 2026",
                    "due_date": "21st Apr 2026", "units_consumed": "151",
                    "charges": [{"type": "fixed", "amount": "900"}], "arrears": "-0.53"}
        if "transcribe" in system:
            return {"usage_history": [{"month": "Mar 2026", "units": 115}, {"month": "Apr 2026", "units": 151}],
                    "current_month_in_history": "2026-04"}
        if "plan" in system:
            return {"plans": [{"question_id": "Q1", "computations": [{"name": "a", "expr": "avg(usage_units)"}]}]}
        qs = [l.split(":")[0] for l in user.split("QUESTIONS:")[1].splitlines() if l.startswith("Q")]
        return {"answers": [{"question_id": q, "answer": f"ans {q}, with comma"} for q in qs[:-1]]}  # drop last -> fallback


def test_end_to_end(tmp_path: Path):
    bills = tmp_path / "bills"
    bills.mkdir()
    Image.new("RGB", (50, 50), "white").save(bills / "KESC_0001.png")
    l1, l2 = make_templates(bills)
    run(FakeLLM(), bills, l1, l2, tmp_path / "out", tmp_path / "cache", "m", 1)
    rows1 = list(csv.DictReader(open(tmp_path / "out/level1.csv", encoding="utf-8")))
    data = json.loads(rows1[0]["json"])
    assert data["bill_month"] == "2026-04" and data["due_date"] == "2026-04-21" and data["arrears"] == -0.53
    rows2 = list(csv.DictReader(open(tmp_path / "out/level2.csv", encoding="utf-8")))
    assert len(rows2) == len(QUESTIONS) == 12 and all(r["answer"] for r in rows2)
