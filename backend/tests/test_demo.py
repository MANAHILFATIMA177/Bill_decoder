"""Sample bills and the no-model demo mode."""
from dataclasses import replace

from fastapi.testclient import TestClient

from billdecoder.config import ConfigError
from billdecoder.demo_answers import DEMO_FALLBACK, answer
from billdecoder.questions import QUESTIONS
from server.main import create_app
from tests.test_api import make_settings


def no_model():
    raise ConfigError("no key")


def demo_client(tmp_path):
    return TestClient(create_app(no_model, replace(make_settings(tmp_path), demo_mode=True), inline_jobs=True))


def test_samples_are_added_once(tmp_path):
    with demo_client(tmp_path) as c:
        first = c.post("/api/samples").json()
        assert len(first) == 3 and all(b["status"] == "done" for b in first)
        assert c.post("/api/samples").json() == []
        assert len(c.get("/api/bills").json()) == 3
        assert c.get(f"/api/bills/{first[0]['id']}/image").status_code == 200


def test_health_reports_demo(tmp_path, monkeypatch):
    monkeypatch.setattr("server.main.load_config", no_model)
    with TestClient(create_app(None, replace(make_settings(tmp_path), demo_mode=True))) as c:
        h = c.get("/api/health").json()
        assert h["configured"] is True and h["provider"] == "demo"


def test_sample_questions_answer_without_a_model(tmp_path):
    with demo_client(tmp_path) as c:
        bill = c.post("/api/samples").json()[0]
        r = c.post(f"/api/bills/{bill['id']}/questions", json={"question": QUESTIONS[1]})
        assert r.status_code == 200 and "highest" in r.json()["answer"]
        r = c.post(f"/api/bills/{bill['id']}/questions", json={"question": "Why is it so high?"})
        assert r.json()["answer"] == DEMO_FALLBACK


def test_every_standard_answer_is_computed_from_stats():
    import json
    from pathlib import Path
    smp = json.loads((Path(__file__).parents[1] / "demo" / "samples.json").read_text())[0]
    got = [answer(q, smp["level1"], smp["stats"]) for q in QUESTIONS]
    assert "197 units" in got[1] and "277" in got[3] and "158 units now against 20" in got[4]
