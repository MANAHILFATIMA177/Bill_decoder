"""Level 1: structured extraction."""
import logging

from . import prompts
from .llm import LLM, Image, LLMError
from .normalize import FIELDS, empty_level1, normalize_level1
from .validate import validate_level1

log = logging.getLogger(__name__)


def is_empty(level1: dict) -> bool:
    """True when almost nothing was extracted (a failed or garbage reply)."""
    filled = sum(1 for k in FIELDS if k not in ("charges", "taxes") and level1.get(k) is not None)
    return filled < 5


def _retry_hint(issues: list[dict]) -> str:
    lines = "\n".join(f"- {i['message']}" for i in issues if i["level"] == "error")
    return (f"\n\nNOTE: a previous reading of this bill looked inconsistent:\n{lines}\n"
            "Look at the image again and check each amount digit by digit. Still copy values exactly "
            "as printed; do NOT adjust numbers just to make totals match.")


def extract_level1_with_report(llm: LLM, image: Image, bill_id: str, attempts: int = 3,
                               raise_on_llm_error: bool = False) -> tuple[dict, list[dict]]:
    """Extract, validate, and retry when the result is empty or internally inconsistent.

    Returns (level1, issues). Falls back to the best result seen, or a null-filled schema; the
    best attempt is the one with the fewest consistency errors. Fatal provider errors (bad key or
    model) always raise. With `raise_on_llm_error` (web API) a provider outage raises too; the batch
    CLI leaves it off so one bad bill never stops a run.
    """
    best, best_issues, best_errors = empty_level1(bill_id), [], None
    last_llm_error: LLMError | None = None
    hint = ""
    for i in range(attempts):
        try:
            raw = llm.complete_json(prompts.LEVEL1_SYSTEM, prompts.LEVEL1_USER + hint, [image])
            result = normalize_level1(raw, bill_id)
        except LLMError as e:
            if e.fatal:  # bad key / model: every further attempt would fail the same way
                raise
            log.warning("%s: level 1 attempt %d/%d failed: %s", bill_id, i + 1, attempts, e)
            last_llm_error = e
            continue
        except Exception as e:
            log.warning("%s: level 1 attempt %d/%d failed: %s", bill_id, i + 1, attempts, e)
            continue
        if is_empty(result):
            log.warning("%s: level 1 reply nearly empty (attempt %d/%d)", bill_id, i + 1, attempts)
            continue
        issues = validate_level1(result)
        errors = [x for x in issues if x["level"] == "error"]
        if best_errors is None or len(errors) < best_errors:
            best, best_issues, best_errors = result, issues, len(errors)
        if not errors:
            return result, issues
        log.warning("%s: level 1 inconsistent (attempt %d/%d): %s", bill_id, i + 1, attempts,
                    "; ".join(x["message"] for x in errors))
        hint = _retry_hint(issues)
        if i >= 1:  # one corrective retry is enough; keep the best attempt
            break
    if best_errors is None:
        log.error("%s: level 1 extraction failed; emitting null-filled schema", bill_id)
        if last_llm_error is not None and raise_on_llm_error:
            raise last_llm_error  # provider outage, not an unreadable bill: say so
    return best, best_issues


def extract_level1(llm: LLM, image: Image, bill_id: str, attempts: int = 3) -> dict:
    return extract_level1_with_report(llm, image, bill_id, attempts)[0]
