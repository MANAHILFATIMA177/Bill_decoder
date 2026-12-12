"""Consistency checks on extracted Level 1 data.

Bills are extracted *as printed*, so these checks never change values. They only flag
likely misreads so the extractor can retry once and the UI can show a warning.
"""
from datetime import date

TOL = 1.5  # PKR; bills round to whole rupees in places


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _d(s):
    try:
        return date.fromisoformat(s)
    except (TypeError, ValueError):
        return None


def validate_level1(d: dict) -> list[dict]:
    """Return a list of {level: 'error'|'warning', code, message}. Empty list = looks consistent."""
    out: list[dict] = []

    def add(level, code, msg):
        out.append({"level": level, "code": code, "message": msg})

    charges, taxes = d.get("charges") or [], d.get("taxes") or []
    tc, tt, cb = d.get("total_charges"), d.get("total_taxes"), d.get("current_bill")

    if charges and _num(tc):
        s = round(sum(c["amount"] for c in charges), 2)
        if abs(s - tc) > TOL:
            add("error", "charges_sum", f"Charge lines add up to {s}, but the printed subtotal is {tc}.")
    if taxes and _num(tt):
        s = round(sum(t["amount"] for t in taxes), 2)
        if abs(s - tt) > TOL:
            add("error", "taxes_sum", f"Tax lines add up to {s}, but the printed subtotal is {tt}.")
    if _num(tc) and _num(tt) and _num(cb) and abs(tc + tt - cb) > TOL:
        add("warning", "bill_total", f"Charges ({tc}) + taxes ({tt}) differ from the current bill ({cb}).")

    pr, cr, u = d.get("previous_reading"), d.get("current_reading"), d.get("units_consumed")
    if _num(pr) and _num(cr) and _num(u) and abs((cr - pr) - u) > 1:
        add("warning", "readings",
            f"Meter readings differ by {round(cr - pr, 2)} but {u} units are billed "
            "(normal for multi-register or net-metered bills).")

    issue, due = _d(d.get("issue_date")), _d(d.get("due_date"))
    if issue and due and due < issue:
        add("warning", "dates", "The due date is earlier than the issue date.")

    pw, pa = d.get("payable_within_due_date"), d.get("payable_after_due_date")
    if _num(pw) and _num(pa) and pw > 0 and pa < pw - TOL:
        add("warning", "late_amount", "The after-due-date amount is lower than the on-time amount.")

    for key in ("provider", "due_date", "current_bill"):
        if d.get(key) is None:
            add("warning", "missing", f"'{key}' could not be read from the bill.")
    return out
