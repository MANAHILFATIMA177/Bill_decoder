"""FastAPI backend for the Utility Bill Decoder.

Run (from backend/):   uvicorn --factory server.main:create_default_app --reload --port 8000
Interactive docs:      http://localhost:8000/docs   (disabled when APP_ENV=production)
"""
import asyncio
import csv
import io
import json
import logging
import os
import threading
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
from typing import Callable

from fastapi import APIRouter, Depends, FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from billdecoder.config import ConfigError, load_config
from billdecoder.images import prepare_image
from billdecoder.llm import LLM, LLMError
from billdecoder.questions import QUESTIONS
from billdecoder.demo_answers import DEMO_FALLBACK, answer as demo_answer
from billdecoder.service import ask

from . import db as dbm
from .jobs import JobRunner, friendly_error
from .schemas import AskRequest, BillSummary, Health
from .security import RateLimiter, enforce_rate_limit, get_owner, security_headers
from .settings import Settings

VERSION = "2.1.0"
DEMO_DIR = Path(__file__).resolve().parent.parent / "demo"
SAMPLE_PREFIX = "Sample_"
log = logging.getLogger("billdecoder.api")
ALLOWED_TYPES = {"image/png", "image/jpeg", "image/webp"}
CSV_HEADERS = {"level1": ["bill_id", "json"], "level2": ["bill_id", "question_id", "question", "answer"]}


class SPAFiles(StaticFiles):
    """Static files with sensible caching: hashed assets are immutable, index.html is never cached."""

    async def get_response(self, path, scope):
        resp = await super().get_response(path, scope)
        resp.headers["Cache-Control"] = ("public, max-age=31536000, immutable"
                                         if path.startswith("assets/") else "no-cache")
        return resp


def create_app(llm_factory: Callable[[], LLM] | None = None, settings: Settings | None = None,
               inline_jobs: bool = False) -> FastAPI:
    """App factory. Tests pass a fake `llm_factory`, temp `settings` and `inline_jobs=True`."""
    s = settings or Settings.from_env()
    s.data_dir.mkdir(parents=True, exist_ok=True)
    sessions = dbm.make_session_factory(s.db_url)

    llm_lock, llm_box = threading.Lock(), {"llm": None}
    factory = llm_factory or (lambda: LLM(load_config()))

    def get_llm() -> LLM:
        with llm_lock:
            if llm_box["llm"] is None:
                llm_box["llm"] = factory()  # may raise ConfigError
            return llm_box["llm"]

    runner = JobRunner(sessions, get_llm, s.job_workers, inline=inline_jobs)

    def sweep() -> None:
        with sessions() as db:
            n = dbm.purge_older_than(db, s.retention_days)
            m = dbm.fail_stale(db, s.stale_job_minutes)
        if n or m:
            log.info("maintenance: purged %d old bills, failed %d stale jobs", n, m)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        await run_in_threadpool(sweep)

        async def loop():
            while True:
                await asyncio.sleep(600)
                try:
                    await run_in_threadpool(sweep)
                except Exception:  # noqa: BLE001
                    log.exception("maintenance failed")
        task = asyncio.create_task(loop())
        yield
        task.cancel()
        runner.shutdown()

    app = FastAPI(title="Utility Bill Decoder API", version=VERSION, lifespan=lifespan,
                  docs_url="/docs" if s.enable_docs else None, redoc_url=None,
                  openapi_url="/openapi.json" if s.enable_docs else None)
    app.state.settings, app.state.limiter = s, RateLimiter(s.rate_limit_per_minute)
    app.state.sessions, app.state.runner = sessions, runner

    app.add_middleware(CORSMiddleware, allow_origins=list(s.cors_origins), allow_credentials=True,
                       allow_methods=["GET", "POST", "DELETE"], allow_headers=["Content-Type"])

    @app.middleware("http")
    async def headers(request: Request, call_next):
        try:
            response = await call_next(request)
        except Exception:  # noqa: BLE001 - never leak a traceback to the client
            log.exception("unhandled error on %s %s", request.method, request.url.path)
            response = JSONResponse({"detail": "Internal server error."}, status_code=500)
        security_headers(request, response, s.environment == "production")
        return response

    def db_session():
        with sessions() as db:
            yield db

    def need_bill(db, bill_id: str, owner: str) -> dbm.Bill:
        b = dbm.get_owned(db, bill_id, owner) if len(bill_id) == 16 else None
        if b is None:
            raise HTTPException(404, "Bill not found")
        return b

    api = APIRouter(prefix="/api")

    @api.get("/health", response_model=Health)
    def health(response: Response):
        try:
            with sessions() as db:
                db.execute(text("SELECT 1"))
        except Exception:  # noqa: BLE001
            log.exception("health check: database unavailable")
            response.status_code = 503
            return Health(status="error", configured=False, version=VERSION, detail="Database unavailable")
        try:
            if llm_factory is not None:
                return Health(status="ok", configured=True, version=VERSION, provider="test", model="test")
            cfg = load_config()
            return Health(status="ok", configured=True, version=VERSION, provider=cfg.provider, model=cfg.model)
        except ConfigError as e:
            if s.demo_mode:
                return Health(status="ok", configured=True, version=VERSION, provider="demo", model="demo (no model)")
            return Health(status="ok", configured=False, version=VERSION, detail=str(e))

    @api.get("/questions")
    def suggested_questions() -> list[str]:
        return QUESTIONS

    @api.get("/bills", response_model=list[BillSummary])
    def list_bills(owner: str = Depends(get_owner), db=Depends(db_session)):
        out = []
        for b in dbm.list_owned(db, owner):
            l1 = b.level1 or {}
            out.append(BillSummary(id=b.id, filename=b.filename, created_at=dbm._iso(b.created_at),
                                   status=b.status, error=b.error, provider=l1.get("provider"),
                                   bill_month=l1.get("bill_month"), current_bill=l1.get("current_bill"),
                                   units_consumed=l1.get("units_consumed"), warnings=sum(1 for i in (b.issues or []) if i.get("level") == "error" or i.get("code") != "readings")))
        return out

    @api.post("/bills", status_code=202)
    async def upload_bill(request: Request, file: UploadFile = File(...), owner: str = Depends(get_owner)):
        enforce_rate_limit(request, owner)
        if file.content_type not in ALLOWED_TYPES:
            raise HTTPException(415, "Upload a PNG, JPG or WebP image of the bill.")
        data = await file.read(s.max_upload_bytes + 1)
        if len(data) > s.max_upload_bytes:
            raise HTTPException(413, f"Image is larger than {s.max_upload_bytes / 1024 / 1024:g} MB.")
        try:
            jpeg, _ = await run_in_threadpool(prepare_image, data)
        except ValueError:
            raise HTTPException(422, "That file is not a readable image.") from None
        try:
            get_llm()  # fail fast (503) rather than accept a bill we cannot analyse
        except ConfigError as e:
            raise HTTPException(503, f"The reading service is not configured: {e}") from e

        def create() -> dict:
            with sessions() as db:
                if dbm.count_owned(db, owner) >= s.max_bills_per_owner:
                    raise HTTPException(409, f"You can keep up to {s.max_bills_per_owner} bills. Delete one to add another.")
                if dbm.count_since(db, dbm.utcnow() - timedelta(days=1)) >= s.daily_analysis_cap:
                    raise HTTPException(503, "The service has reached its daily limit. Please try again tomorrow.")
                bill = dbm.Bill(owner=owner, filename=(Path(file.filename or "bill").name or "bill")[:200])
                bill.image = dbm.BillImage(data=jpeg)
                db.add(bill)
                db.commit()
                return bill.id
        bill_id = await run_in_threadpool(create)
        await run_in_threadpool(runner.submit, bill_id)

        def load() -> dict:
            with sessions() as db:
                return dbm.bill_dict(db.get(dbm.Bill, bill_id))
        return await run_in_threadpool(load)

    @api.post("/samples")
    def add_samples(owner: str = Depends(get_owner), db=Depends(db_session)):
        """Add the bundled sample bills to this visitor's list. No model call, so it costs nothing."""
        have = {b.filename for b in dbm.list_owned(db, owner)}
        samples = json.loads((DEMO_DIR / "samples.json").read_text(encoding="utf-8"))
        room = s.max_bills_per_owner - dbm.count_owned(db, owner)
        added = []
        for smp in samples:
            if smp["filename"] in have:
                continue
            if room <= 0:
                raise HTTPException(409, f"You can keep up to {s.max_bills_per_owner} bills. Delete one to add samples.")
            bill = dbm.Bill(owner=owner, filename=smp["filename"], status="done", level1=smp["level1"],
                            issues=smp["issues"], context=smp["context"], stats=smp["stats"])
            bill.image = dbm.BillImage(data=(DEMO_DIR / "images" / smp["image"]).read_bytes())
            db.add(bill)
            room -= 1
            added.append(bill)
        db.commit()
        return [dbm.bill_dict(b) for b in added]

    @api.get("/bills/{bill_id}")
    def get_bill(bill_id: str, owner: str = Depends(get_owner), db=Depends(db_session)):
        return dbm.bill_dict(need_bill(db, bill_id, owner))

    @api.get("/bills/{bill_id}/image")
    def get_image(bill_id: str, owner: str = Depends(get_owner), db=Depends(db_session)):
        b = need_bill(db, bill_id, owner)
        return Response(b.image.data, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})

    @api.delete("/bills/{bill_id}", status_code=204)
    def delete_bill(bill_id: str, owner: str = Depends(get_owner), db=Depends(db_session)):
        db.delete(need_bill(db, bill_id, owner))
        db.commit()
        return Response(status_code=204)

    @api.post("/bills/{bill_id}/questions")
    async def ask_question(bill_id: str, body: AskRequest, request: Request, owner: str = Depends(get_owner)):
        enforce_rate_limit(request, owner)

        def read() -> tuple[bytes, dict, dict, dict, str]:
            with sessions() as db:
                b = need_bill(db, bill_id, owner)
                if b.status != "done":
                    raise HTTPException(409, "This bill has not finished processing.")
                return b.image.data, b.level1, b.context, b.stats or {}, b.filename
        image, level1, context, stats, filename = await run_in_threadpool(read)
        try:
            try:
                llm = get_llm()
            except ConfigError:
                if not filename.startswith(SAMPLE_PREFIX):
                    raise
                llm = None  # sample bill and no model: answer the standard questions from the stored stats
            if llm is None:
                answer = demo_answer(body.question, level1, stats) or DEMO_FALLBACK
            else:
                answer = await run_in_threadpool(ask, llm, (image, "image/jpeg"), level1, context, body.question)
        except ConfigError as e:
            raise HTTPException(503, f"The reading service is not configured: {e}") from e
        except Exception as e:  # noqa: BLE001
            log.exception("question failed")
            raise HTTPException(502, friendly_error(e)) from None

        def save() -> dict:
            with sessions() as db:
                b = need_bill(db, bill_id, owner)  # may have been deleted meanwhile -> 404
                q = dbm.QARecord(bill_id=b.id, question=body.question, answer=answer)
                db.add(q)
                db.commit()
                return dbm.qa_dict(q)
        return await run_in_threadpool(save)

    def csv_response(kind: str, rows: list[dict]) -> Response:
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=CSV_HEADERS[kind])
        w.writeheader()
        w.writerows(rows)
        return Response(buf.getvalue(), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{kind}.csv"'})

    @api.get("/export/level1.csv")
    def export_level1(owner: str = Depends(get_owner), db=Depends(db_session)):
        rows = [{"bill_id": Path(b.filename).stem,
                 "json": json.dumps(b.level1, separators=(",", ":"), ensure_ascii=False)}
                for b in reversed(dbm.list_owned(db, owner)) if b.status == "done"]
        return csv_response("level1", rows)

    @api.get("/export/level2.csv")
    def export_level2(owner: str = Depends(get_owner), db=Depends(db_session)):
        rows = [{"bill_id": Path(b.filename).stem, "question_id": f"Q{i}", "question": q.question, "answer": q.answer}
                for b in reversed(dbm.list_owned(db, owner)) if b.status == "done"
                for i, q in enumerate(b.qa, 1)]
        return csv_response("level2", rows)

    app.include_router(api)

    @app.exception_handler(404)
    async def not_found(request: Request, exc):
        if request.url.path.startswith("/api/"):
            return JSONResponse({"detail": getattr(exc, "detail", "Not found")}, status_code=404)
        index = s.frontend_dist / "index.html"  # single-page app: unknown paths load the app
        if index.exists() and request.method == "GET":
            from fastapi.responses import FileResponse
            return FileResponse(index, headers={"Cache-Control": "no-cache"})
        return JSONResponse({"detail": "Not found"}, status_code=404)

    if s.frontend_dist.exists():  # production: one process serves API + built UI
        app.mount("/", SPAFiles(directory=s.frontend_dist, html=True), name="ui")
    return app


def create_default_app() -> FastAPI:
    """Entry point for uvicorn:  uvicorn --factory server.main:create_default_app"""
    if not logging.getLogger().handlers:
        logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper(),
                            format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    return create_app()
