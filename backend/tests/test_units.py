import pytest
from billdecoder.calc import safe_eval
from billdecoder.normalize import normalize_level1, to_date, to_month, to_number
from billdecoder.llm import parse_json


def test_numbers():
    assert to_number("Rs. 19,964") == 19964
    assert to_number("38209CR") == -38209
    assert to_number("54770CR") == -54770
    assert to_number(3.0) == 3 and to_number("abc") is None and to_number(None) is None
    assert to_number("-0.53") == -0.53


def test_dates():
    assert to_date("22nd Sep 2026") == "2026-09-22"
    assert to_date("25 SEP 26") == "2026-09-25"
    assert to_date("17 JUL 26") == "2026-07-17"
    assert to_date("21-Apr-2026") == "2026-04-21"
    assert to_date("garbage") is None
    assert to_month("MAR 2026") == "2026-03" and to_month("Apr-26") == "2026-04"


def test_normalize_schema():
    out = normalize_level1({"provider": "K-Electric", "charges": [
        {"type": "subsidy", "amount": "3332"}, {"type": "weird", "amount": 5},
        {"type": "fixed", "amount": 0}], "taxes": [{"type": "gst", "amount": "1,0"}]}, "KESC_0001")
    assert out["provider"] == "KE"
    assert out["charges"] == [{"type": "subsidy", "amount": -3332}, {"type": "other", "amount": 5}]
    assert out["taxes"] == [{"type": "gst", "amount": 10}] and out["due_date"] is None
    assert len(out) == 18


def test_provider_fallback_from_filename():
    assert normalize_level1({}, "LESCO_0005")["provider"] == "LESCO"


def test_calc():
    v = {"u": [239, 203, 100], "x": 10}
    assert safe_eval("count_if(u, '>', 200)", v) == 2
    assert safe_eval("len([a for a in u if a > 150])", v) == 2
    assert safe_eval("round(avg(u), 2)", v) == 180.67
    assert safe_eval("x / 4 * 100", v) == 250
    for bad in ["__import__('os')", "u.append(1)", "open('f')", "x ** 99"]:
        with pytest.raises(Exception):
            safe_eval(bad, v)


def test_parse_json():
    assert parse_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json('Sure! {"a": 1} done') == {"a": 1}


def test_label_overrides_type():
    out = normalize_level1({"charges": [{"label": "Uniform Quarterly Adjustment", "type": "other", "amount": 5},
                                        {"label": "FCA :Apr-26", "type": "other", "amount": 7}],
                            "taxes": [{"label": "Electricity Duty", "type": "other_tax", "amount": 520.85},
                                      {"label": "MUCT (KMC)", "type": "other_tax", "amount": 20}]})
    assert [c["type"] for c in out["charges"]] == ["quarterly_adjustment", "fpa"]
    assert [t["type"] for t in out["taxes"]] == ["electricity_duty", "municipal_tax"]

def test_calculator_rejects_resource_bombs():
    import pytest

    from billdecoder.calc import safe_eval
    for bad in ("[0] * 10**9", "10**9 * [0]", "'a' * 99999999", "[1]*5000*5000", "9**9**9", "1" * 600):
        with pytest.raises(Exception):
            safe_eval(bad, {})
    assert safe_eval("sum([x * 2 for x in [1, 2, 3]])", {}) == 12
