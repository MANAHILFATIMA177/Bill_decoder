"""API tests with a fake LLM and a temporary SQLite database (no network, no API key)."""
import io
import time
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from billdecoder.config import ConfigError
from billdecoder.llm import LLMError
from server.main import create_app
from server.settings import Settings


class FakeLLM:
    def complete_json(self, system, user, images=None, attempts=3):
        if "data-extraction engine" in system:
            return {"provider": "KE", "tariff": "A1-R", "bill_month": "APR 2026", "due_date": "21 Apr 2026",
                    "issue_date": "07 Apr 2026", "units_consumed": 151, "previous_reading": 8819,
                    "current_reading": 8970, "current_bill": 3430.24, "total_charges": 2860.62,
                    "total_taxes": 569.62, "payable_within_due_date": 3430, "payable_after_due_date": 3716,
                    "charges": [{"type": "fixed", "amount": 2860.62}]}
        if "transcribe" in system:
            return {"usage_history": [{"month": "2026-03", "units": 115}, {"month": "2026-04", "units": 151}],
                    "current_month_in_history": "2026-04", "messages": "ref 12345678901234 ok"}
        if "plan" in system:
            return {"plans": []}
        qs = [l.split(":")[0] for l in user.split("QUESTIONS:")[1].splitlines() if l.startswith("Q")]
        return {"answers": [{"question_id": q, "answer": "You owe PKR 3,430."} for q in qs]}


class DownLLM:
    """Provider is unreachable (non-fatal) / key is wrong (fatal)."""
    def __init__(self, fatal=False):
        self.fatal = fatal

    def complete_json(self, *a, **k):
        raise LLMError("provider says no", fatal=self.fatal)


def png_bytes(size=(60, 60)):
    b = io.BytesIO()
    Image.new("RGB", size, "white").save(b, "PNG")
    return b.getvalue()


def make_settings(tmp_path, **kw):
    return replace(Settings(), data_dir=tmp_path, database_url=f"sqlite:///{tmp_path/'t.db'}",
                   frontend_dist=tmp_path / "no-ui", rate_limit_per_minute=0, **kw)


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(FakeLLM, make_settings(tmp_path), inline_jobs=True)) as c:
        yield c


def upload(client, name="KESC_0008.png", data=None, ctype="image/png"):
    return client.post("/api/bills", files={"file": (name, data or png_bytes(), ctype)})


def test_health_and_questions(client):
    h = client.get("/api/health").json()
    assert h["status"] == "ok" and h["configured"] is True
    assert len(client.get("/api/questions").json()) == 12


def test_upload_is_accepted_then_completes(client):
    r = upload(client)
    assert r.status_code == 202
    rec = client.get(f"/api/bills/{r.json()['id']}").json()  # inline jobs: already finished
    assert rec["status"] == "done" and rec["error"] is None
    assert rec["level1"]["bill_month"] == "2026-04" and rec["level1"]["due_date"] == "2026-04-21"
    assert rec["stats"]["current_units"] == 151
    assert "12345678901234" not in str(rec["context"])  # identifiers scrubbed
    assert rec["level1"]["provider"] == "KE"


def test_list_get_image_delete(client):
    bid = upload(client).json()["id"]
    listing = client.get("/api/bills").json()
    assert [b["id"] for b in listing] == [bid] and listing[0]["status"] == "done"
    assert listing[0]["provider"] == "KE"
    assert client.get(f"/api/bills/{bid}").json()["filename"] == "KESC_0008.png"
    img = client.get(f"/api/bills/{bid}/image")
    assert img.headers["content-type"] == "image/jpeg" and img.content[:2] == b"\xff\xd8"
    assert client.delete(f"/api/bills/{bid}").status_code == 204
    assert client.get(f"/api/bills/{bid}").status_code == 404
    assert client.get("/api/bills").json() == []


def test_ask_persists_and_exports(client):
    bid = upload(client).json()["id"]
    r = client.post(f"/api/bills/{bid}/questions", json={"question": "How much do I owe?"})
    assert r.status_code == 200 and "3,430" in r.json()["answer"]
    assert len(client.get(f"/api/bills/{bid}").json()["qa"]) == 1
    l1, l2 = client.get("/api/export/level1.csv"), client.get("/api/export/level2.csv")
    assert l1.text.startswith("bill_id,json") and "KESC_0008" in l1.text
    assert "Q1" in l2.text and "How much do I owe?" in l2.text
    assert "attachment" in l1.headers["content-disposition"]


def test_rejects_bad_uploads(client):
    assert upload(client, "a.txt", b"hello", "text/plain").status_code == 415
    assert upload(client, "a.png", b"not really a png", "image/png").status_code == 422


def test_rejects_oversize_upload(tmp_path):
    s = replace(make_settings(tmp_path), max_upload_bytes=1000)
    with TestClient(create_app(FakeLLM, s, inline_jobs=True)) as c:
        assert upload(c, data=png_bytes((400, 400))).status_code == 413


def test_rejects_decompression_bomb(client, monkeypatch):
    monkeypatch.setattr("billdecoder.images.MAX_PIXELS", 100)
    assert upload(client, data=png_bytes((60, 60))).status_code == 422


def test_unknown_and_malformed_ids(client):
    assert client.get("/api/bills/..%2F..%2Fetc").status_code == 404
    assert client.get("/api/bills/0000000000000000").status_code == 404
    assert client.post("/api/bills/0000000000000000/questions", json={"question": "hello?"}).status_code == 404


def test_question_validation(client):
    bid = upload(client).json()["id"]
    assert client.post(f"/api/bills/{bid}/questions", json={"question": "x"}).status_code == 422
    assert client.post(f"/api/bills/{bid}/questions", json={"question": "   "}).status_code == 422


def test_visitors_cannot_see_each_others_bills(tmp_path):
    app = create_app(FakeLLM, make_settings(tmp_path), inline_jobs=True)
    with TestClient(app) as alice, TestClient(app) as bob:
        bid = upload(alice).json()["id"]
        assert alice.get(f"/api/bills/{bid}").status_code == 200
        assert bob.get(f"/api/bills/{bid}").status_code == 404
        assert bob.get(f"/api/bills/{bid}/image").status_code == 404
        assert bob.delete(f"/api/bills/{bid}").status_code == 404
        assert bob.post(f"/api/bills/{bid}/questions", json={"question": "How much?"}).status_code == 404
        assert bob.get("/api/bills").json() == []
        assert bid not in bob.get("/api/export/level1.csv").text + bob.get("/api/export/level2.csv").text
        assert "KESC_0008" not in bob.get("/api/export/level1.csv").text


def test_session_cookie_is_httponly(client):
    c = client.get("/api/bills").headers["set-cookie"].lower()
    assert "httponly" in c and "samesite=lax" in c


def test_unconfigured_model_gives_503(tmp_path):
    def broken():
        raise ConfigError("API_KEY is missing")
    with TestClient(create_app(broken, make_settings(tmp_path), inline_jobs=True)) as c:
        r = upload(c)
        assert r.status_code == 503 and "API_KEY" in r.json()["detail"]
        assert c.get("/api/bills").json() == []  # nothing half-created


@pytest.mark.parametrize("fatal,needle", [(False, "try again"), (True, "site owner")])
def test_provider_failure_is_reported_not_called_unreadable(tmp_path, fatal, needle):
    with TestClient(create_app(lambda: DownLLM(fatal), make_settings(tmp_path), inline_jobs=True)) as c:
        bid = upload(c).json()["id"]
        rec = c.get(f"/api/bills/{bid}").json()
        assert rec["status"] == "failed" and needle in rec["error"]
        assert "provider says no" not in rec["error"]  # provider internals never reach the visitor
        assert c.post(f"/api/bills/{bid}/questions", json={"question": "How much?"}).status_code == 409


def test_background_job_flow(tmp_path):
    """Default (non-inline) mode: upload returns 'processing', then the worker finishes it."""
    with TestClient(create_app(FakeLLM, make_settings(tmp_path))) as c:
        r = upload(c)
        assert r.status_code == 202 and r.json()["status"] in {"processing", "done"}
        bid = r.json()["id"]
        for _ in range(100):
            if c.get(f"/api/bills/{bid}").json()["status"] == "done":
                break
            time.sleep(0.05)
        assert c.get(f"/api/bills/{bid}").json()["status"] == "done"


def test_rate_limit(tmp_path):
    s = replace(make_settings(tmp_path), rate_limit_per_minute=2)
    with TestClient(create_app(FakeLLM, s, inline_jobs=True)) as c:
        assert [upload(c).status_code for _ in range(3)] == [202, 202, 429]
        assert "retry-after" in upload(c).headers


def test_per_visitor_and_daily_caps(tmp_path):
    s = replace(make_settings(tmp_path), max_bills_per_owner=1)
    with TestClient(create_app(FakeLLM, s, inline_jobs=True)) as c:
        assert upload(c).status_code == 202 and upload(c).status_code == 409
    s = replace(make_settings(tmp_path / "x"), daily_analysis_cap=1)
    with TestClient(create_app(FakeLLM, s, inline_jobs=True)) as a, TestClient(create_app(FakeLLM, s, inline_jobs=True)) as _:
        assert upload(a).status_code == 202 and upload(a).status_code == 503


def test_retention_purges_old_bills_and_fails_stale_jobs(tmp_path):
    from datetime import timedelta

    from server import db as dbm
    app = create_app(FakeLLM, make_settings(tmp_path), inline_jobs=True)
    with TestClient(app) as c:
        old, fresh = upload(c).json()["id"], upload(c).json()["id"]
        with app.state.sessions() as db:
            db.get(dbm.Bill, old).created_at = dbm.utcnow() - timedelta(days=40)
            b = db.get(dbm.Bill, fresh)
            b.status, b.created_at = "processing", dbm.utcnow() - timedelta(hours=1)
            db.commit()
            assert dbm.purge_older_than(db, 30) == 1
            assert dbm.fail_stale(db, 10) == 1
        assert c.get(f"/api/bills/{old}").status_code == 404
        assert c.get(f"/api/bills/{fresh}").json()["status"] == "failed"


def test_security_headers_and_no_docs_in_production(tmp_path):
    s = replace(make_settings(tmp_path), environment="production", enable_docs=False)
    with TestClient(create_app(FakeLLM, s)) as c:
        r = c.get("/api/health")
        assert r.headers["x-content-type-options"] == "nosniff" and "default-src 'self'" in r.headers["content-security-policy"]
        assert r.headers["cache-control"] == "no-store"
        assert c.get("/docs").status_code == 404


def test_serves_frontend_with_spa_fallback(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>app</html>")
    (dist / "assets" / "a.js").write_text("1")
    s = replace(make_settings(tmp_path), frontend_dist=dist)
    with TestClient(create_app(FakeLLM, s)) as c:
        assert c.get("/").text == "<html>app</html>"
        assert c.get("/some/deep/link").text == "<html>app</html>"
        assert "immutable" in c.get("/assets/a.js").headers["cache-control"]
        assert c.get("/api/nope").status_code == 404 and c.get("/api/nope").json()["detail"]
