"""Background analysis of uploaded bills.

An analysis makes several model calls and can take a minute, which is longer than most reverse proxies
wait for a single HTTP request. So `POST /api/bills` stores the image, answers immediately with
`status: "processing"`, and a worker thread fills in the result. The browser polls `GET /api/bills/{id}`.
"""
import logging
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

from sqlalchemy.orm import Session, sessionmaker

from billdecoder.config import ConfigError
from billdecoder.llm import LLM, LLMError
from billdecoder.redact import redact_obj
from billdecoder.service import UnreadableBill, analyze

from .db import Bill

log = logging.getLogger("billdecoder.jobs")


def friendly_error(e: Exception) -> str:
    """What the visitor sees. Provider details stay in the server log."""
    if isinstance(e, UnreadableBill):
        return str(e)
    if isinstance(e, ConfigError):
        return "The reading service is not configured yet. Please tell the site owner."
    if isinstance(e, LLMError) and e.fatal:
        return "The reading service rejected the request (check the API key and model settings). Please tell the site owner."
    if isinstance(e, LLMError):
        return "The reading service is busy or unreachable right now. Please try again in a few minutes."
    return "Something went wrong while reading this bill. Please try again."


class JobRunner:
    def __init__(self, sessions: sessionmaker[Session], get_llm: Callable[[], LLM], workers: int = 2,
                 inline: bool = False):
        self.sessions, self.get_llm, self.inline = sessions, get_llm, inline
        self.pool = None if inline else ThreadPoolExecutor(max_workers=max(1, workers), thread_name_prefix="analyze")

    def submit(self, bill_id: str) -> None:
        if self.inline:  # tests: run to completion before the request returns
            self._run(bill_id)
        else:
            self.pool.submit(self._run, bill_id)

    def shutdown(self) -> None:
        if self.pool:
            self.pool.shutdown(wait=False, cancel_futures=True)

    def _run(self, bill_id: str) -> None:
        try:
            with self.sessions() as db:
                bill = db.get(Bill, bill_id)
                if bill is None or bill.status != "processing":
                    return
                image, name = bill.image.data, Path(bill.filename).stem[:60]
            result = analyze(self.get_llm(), (image, "image/jpeg"), name)  # no DB session held during model calls
            self._finish(bill_id, status="done", level1=result.level1, issues=result.issues,
                         context=redact_obj(result.context), stats=result.stats)
        except Exception as e:  # noqa: BLE001 - a job must always end in a terminal state
            if isinstance(e, (UnreadableBill, ConfigError)):
                log.warning("bill %s: %s", bill_id, e)
            else:
                log.exception("bill %s: analysis failed", bill_id)
            self._finish(bill_id, status="failed", error=friendly_error(e))

    def _finish(self, bill_id: str, **fields) -> None:
        try:
            with self.sessions() as db:
                bill = db.get(Bill, bill_id)
                if bill is None:  # visitor deleted it while it was processing
                    return
                for k, v in fields.items():
                    setattr(bill, k, v)
                db.commit()
        except Exception:  # noqa: BLE001
            log.exception("bill %s: could not save result", bill_id)
