"""Deterministic clean-up of model output so Level 1 JSON always matches the schema."""
import re

CHARGE_TYPES = {"energy", "fixed", "fpa", "quarterly_adjustment", "surcharge",
                "meter_rent", "subsidy", "other"}
TAX_TYPES = {"gst", "electricity_duty", "income_tax", "municipal_tax", "other_tax"}
PROVIDER_ALIASES = {"KE": "KE", "KESC": "KE", "K-ELECTRIC": "KE", "KELECTRIC": "KE",
                    "LESCO": "LESCO", "IESCO": "IESCO"}
MONTHS = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}

FIELDS = ["provider", "tariff", "sanctioned_load_kw", "bill_month", "reading_date",
          "issue_date", "due_date", "previous_reading", "current_reading", "units_consumed",
          "charges", "total_charges", "taxes", "total_taxes", "current_bill", "arrears",
          "payable_within_due_date", "payable_after_due_date"]
NUMERIC = ["sanctioned_load_kw", "previous_reading", "current_reading", "units_consumed",
           "total_charges", "total_taxes", "current_bill", "arrears",
           "payable_within_due_date", "payable_after_due_date"]


def to_number(v):
    """'Rs. 19,964' -> 19964, '38209CR' -> -38209, '(5)' -> -5, junk -> None."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        f = float(v)
    else:
        s = str(v).strip()
        neg = bool(re.search(r"\bCR\b|CR$", s, re.I)) or (s.startswith("(") and s.endswith(")"))
        s = re.sub(r"(?i)\bCR\b|CR$|rs\.?|pkr|[,\s()]", "", s)
        m = re.fullmatch(r"[-+]?\d*\.?\d+", s)
        if not m:
            return None
        f = float(s)
        if neg and f > 0:
            f = -f
    return int(f) if f == int(f) else round(f, 2)


def _year(y: str) -> int:
    n = int(y)
    return 2000 + n if n < 100 else n


def to_date(v):
    """Return YYYY-MM-DD or None. Accepts ISO, '22nd Sep 2026', '25 SEP 26', '03/04/2026'."""
    if not v:
        return None
    s = str(v).strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return s
    m = re.search(r"(\d{1,2})(?:st|nd|rd|th)?[\s\-/]*([A-Za-z]{3,})[a-z]*[\s\-/,]*(\d{2,4})", s)
    if m and m.group(2)[:3].lower() in MONTHS:
        return f"{_year(m.group(3)):04d}-{MONTHS[m.group(2)[:3].lower()]:02d}-{int(m.group(1)):02d}"
    m = re.fullmatch(r"(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})", s)
    if m:  # day-first, as printed in Pakistan
        return f"{_year(m.group(3)):04d}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
    return None


def to_month(v):
    """Return YYYY-MM or None. Accepts 'MAR 2026', 'Apr-26', 'SEP 26', '2026-03'."""
    if not v:
        return None
    s = str(v).strip()
    if re.fullmatch(r"\d{4}-\d{2}", s):
        return s
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return s[:7]
    m = re.fullmatch(r"(\d{1,2})[/\-](\d{2})", s)  # KE billing history prints MM/YY
    if m and 1 <= int(m.group(1)) <= 12:
        return f"{_year(m.group(2)):04d}-{int(m.group(1)):02d}"
    m = re.search(r"([A-Za-z]{3,})[a-z]*[\s\-/,]*(\d{2,4})", s)
    if m and m.group(1)[:3].lower() in MONTHS:
        return f"{_year(m.group(2)):04d}-{MONTHS[m.group(1)[:3].lower()]:02d}"
    d = to_date(s)
    return d[:7] if d else None


def classify_charge(label, model_type):
    l = (label or "").lower()
    rules = [("subsidy", r"subsid|relief"), ("meter_rent", r"meter rent|service rent"),
             ("quarterly_adjustment", r"quarterly|\bqta\b"), ("fpa", r"\bfca\b|\bfpa\b|fuel"),
             ("surcharge", r"surcharge"), ("fixed", r"fixed"),
             ("energy", r"variable|energy|cost of electricity|units")]
    for t, pat in rules:
        if re.search(pat, l):
            return t
    return model_type


def classify_tax(label, model_type):
    l = (label or "").lower()
    rules = [("gst", r"sales tax|\bgst\b"), ("income_tax", r"income tax"),
             ("electricity_duty", r"duty|\bed\b"), ("municipal_tax", r"muct|municipal|kmc")]
    for t, pat in rules:
        if re.search(pat, l):
            return t
    return model_type


def _lines(items, allowed, default, is_charge):
    out = []
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict):
            continue
        amt = to_number(it.get("amount"))
        if amt is None or amt == 0:  # skip blank / zero lines
            continue
        t = str(it.get("type", "")).strip().lower()
        t = t if t in allowed else default
        label = it.get("label")  # printed label wins over the model's own type guess
        t = (classify_charge if is_charge else classify_tax)(label, t)
        if is_charge and t == "subsidy":
            amt = -abs(amt)
        out.append({"type": t, "amount": amt})
    return out


def provider_from(value, bill_id: str = ""):
    key = re.sub(r"[^A-Z\-]", "", str(value or "").upper())
    if key in PROVIDER_ALIASES:
        return PROVIDER_ALIASES[key]
    return PROVIDER_ALIASES.get(bill_id.split("_")[0].upper())


def normalize_level1(raw: dict | None, bill_id: str = "") -> dict:
    raw = raw if isinstance(raw, dict) else {}
    out = {
        "provider": provider_from(raw.get("provider"), bill_id),
        "tariff": (str(raw["tariff"]).strip() or None) if raw.get("tariff") else None,
        "bill_month": to_month(raw.get("bill_month")),
        "reading_date": to_date(raw.get("reading_date")),
        "issue_date": to_date(raw.get("issue_date")),
        "due_date": to_date(raw.get("due_date")),
    }
    for k in NUMERIC:
        out[k] = to_number(raw.get(k))
    out["charges"] = _lines(raw.get("charges"), CHARGE_TYPES, "other", True)
    out["taxes"] = _lines(raw.get("taxes"), TAX_TYPES, "other_tax", False)
    return {k: out[k] if k in out else None for k in FIELDS}


def empty_level1(bill_id: str = "") -> dict:
    return normalize_level1({}, bill_id)