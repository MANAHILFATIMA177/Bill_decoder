"""Last line of defence: strip identifiers that must never appear in output (guide §5.2 / §6.1)."""
import re

CNIC = re.compile(r"\b\d{5}-\d{7}-\d\b")
LONG_ID = re.compile(r"(?<![\d.,])\d{10,}(?![\d.,])")  # account / reference / meter-like numbers


def redact(text: str) -> str:
    text = CNIC.sub("[removed]", text)
    return LONG_ID.sub("[removed]", text)


def redact_obj(obj):
    """Recursively redact every string inside nested dict/list data."""
    if isinstance(obj, str):
        return redact(obj)
    if isinstance(obj, list):
        return [redact_obj(x) for x in obj]
    if isinstance(obj, dict):
        return {k: redact_obj(v) for k, v in obj.items()}
    return obj
