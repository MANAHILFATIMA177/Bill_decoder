from billdecoder.extract import extract_level1_with_report
from billdecoder.redact import redact, redact_obj
from billdecoder.validate import validate_level1

GOOD = {"charges": [{"type": "fixed", "amount": 900}, {"type": "energy", "amount": 1960.62}],
        "total_charges": 2860.62, "taxes": [{"type": "gst", "amount": 569.62}], "total_taxes": 569.62,
        "current_bill": 3430.24, "previous_reading": 8819, "current_reading": 8970, "units_consumed": 151,
        "provider": "KE", "due_date": "2026-04-21", "issue_date": "2026-04-07",
        "payable_within_due_date": 3430, "payable_after_due_date": 3716}


def codes(d):
    return {i["code"] for i in validate_level1(d)}


def test_consistent_bill_has_no_issues():
    assert validate_level1(GOOD) == []


def test_sum_mismatch_is_an_error():
    bad = {**GOOD, "charges": [{"type": "fixed", "amount": 90}]}
    issues = validate_level1(bad)
    assert any(i["code"] == "charges_sum" and i["level"] == "error" for i in issues)


def test_warnings_not_errors():
    d = {**GOOD, "units_consumed": 999, "due_date": "2026-04-01", "payable_after_due_date": 100}
    assert {"readings", "dates", "late_amount"} <= codes(d)
    assert all(i["level"] == "warning" for i in validate_level1(d))


def test_missing_fields_flagged():
    assert "missing" in codes({"charges": [], "taxes": []})


def test_nothing_to_check_when_no_subtotal():
    assert validate_level1({**GOOD, "total_charges": None, "total_taxes": None}) == []


def test_redact_cnic_and_long_ids_but_not_amounts():
    assert redact("CNIC 35202-1234567-1 ok") == "CNIC [removed] ok"
    assert redact("ref 12345678901234") == "ref [removed]"
    assert redact("PKR 1,234,567.89 and 3430.24 and 2026") == "PKR 1,234,567.89 and 3430.24 and 2026"
    assert redact_obj({"a": ["x 12345678901"], "n": 5}) == {"a": ["x [removed]"], "n": 5}


class FlakyLLM:
    """First reply has a wrong charge line; the retry returns the correct reading."""
    def __init__(self):
        self.calls = 0

    def complete_json(self, system, user, images=None, attempts=3):
        self.calls += 1
        charges = [{"type": "fixed", "amount": 90}] if self.calls == 1 else [{"type": "fixed", "amount": 900}]
        return {"provider": "KE", "tariff": "A1-R", "bill_month": "2026-04", "due_date": "2026-04-21",
                "units_consumed": 151, "current_bill": 900, "charges": charges, "total_charges": 900}


def test_extractor_retries_once_on_inconsistency_and_keeps_best():
    llm = FlakyLLM()
    result, issues = extract_level1_with_report(llm, (b"x", "image/jpeg"), "KESC_0001")
    assert llm.calls == 2
    assert result["charges"] == [{"type": "fixed", "amount": 900}]
    assert not [i for i in issues if i["level"] == "error"]
