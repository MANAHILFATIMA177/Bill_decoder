"""Level 2: grounded Q&A. Plan calculations -> run them in code -> write answers."""
import json
import logging

from . import prompts
from .calc import safe_eval
from .llm import LLM, Image
from .normalize import to_month, to_number
from .redact import redact, redact_obj

log = logging.getLogger(__name__)
NO_ANSWER = ("The bill does not show enough information for me to answer this reliably, "
             "so I won't guess.")


def extract_context(llm: LLM, image: Image) -> dict:
    """Second vision pass: transcribe history tables, line items and notices."""
    try:
        raw = llm.complete_json(prompts.CONTEXT_SYSTEM, prompts.CONTEXT_USER, [image])
    except Exception as e:
        log.error("context extraction failed: %s", e)
        return {}
    ctx = redact_obj(dict(raw)) if isinstance(raw, dict) else {}
    hist = []
    for r in ctx.get("usage_history") or []:
        if isinstance(r, dict) and to_number(r.get("units")) is not None and to_month(r.get("month")):
            hist.append({"month": to_month(r["month"]), "units": to_number(r["units"])})
    ctx["usage_history"] = hist
    bill = []
    for r in ctx.get("billing_history") or []:
        if isinstance(r, dict):
            bill.append({**r, "month": to_month(r.get("month")) or r.get("month"),
                         "billed_amount": to_number(r.get("billed_amount")),
                         "payment": to_number(r.get("payment"))})
    ctx["billing_history"] = bill
    return ctx


def build_variables(level1: dict, ctx: dict) -> dict:
    cur = ctx.get("current_month_in_history") or level1.get("bill_month")
    hist = ctx.get("usage_history", [])
    prev = [h for h in hist if h["month"] != cur]  # history excluding current month
    v = {k: val for k, val in level1.items() if isinstance(val, (int, float)) and val is not None}
    v.update({
        "usage_months": [h["month"] for h in hist], "usage_units": [h["units"] for h in hist],
        "prev_months": [h["month"] for h in prev], "prev_units": [h["units"] for h in prev],
        "charge_types": [c["type"] for c in level1["charges"]],
        "charge_amounts": [c["amount"] for c in level1["charges"]],
        "tax_types": [t["type"] for t in level1["taxes"]],
        "tax_amounts": [t["amount"] for t in level1["taxes"]],
        "billed_amounts": [b["billed_amount"] for b in ctx.get("billing_history", [])
                           if b["billed_amount"] is not None],
        "payments": [b["payment"] for b in ctx.get("billing_history", []) if b["payment"] is not None],
    })
    return v


def ranked_lines(level1: dict, ctx: dict) -> list[dict]:
    """Biggest positive charge/tax lines, sorted in code (labels from the transcription)."""
    known = {round(abs(x["amount"]), 2) for x in level1.get("charges", []) + level1.get("taxes", [])}
    out, seen = [], set()
    for c in ctx.get("charge_lines") or []:
        a = to_number(c.get("amount")) if isinstance(c, dict) else None
        if a and a > 0 and round(a, 2) in known and (c.get("label"), a) not in seen:
            seen.add((c.get("label"), a))
            out.append({"label": c.get("label"), "amount": a})
    if not out:  # summary-style bills: fall back to the extracted fields
        out = [{"label": f"{x['type']} charges", "amount": x["amount"]} for x in level1.get("charges", []) if x["amount"] > 0]
        if level1.get("total_taxes") and level1["total_taxes"] > 0 and not level1.get("taxes"):
            out.append({"label": "taxes (combined)", "amount": level1["total_taxes"]})
    return sorted(out, key=lambda x: -x["amount"])


def shift_month(m: str, delta: int) -> str:
    y, mo = int(m[:4]), int(m[5:7])
    t = y * 12 + (mo - 1) + delta
    return f"{t // 12:04d}-{t % 12 + 1:02d}"


def _season(rows: list[dict], months: set[int]) -> dict:
    sel = [r for r in rows if int(r["month"][5:7]) in months]
    return {"total": round(sum(r["units"] for r in sel), 2), "months_used": [r["month"] for r in sel]}


def billing_stats(level1: dict, ctx: dict, cur_month, prev_rows: list[dict]) -> dict:
    """Payment behaviour, average billed amount, and last month's bill (all from the bill history)."""
    bh = [b for b in ctx.get("billing_history", []) if isinstance(b.get("month"), str)
          and b["month"] != cur_month and b.get("billed_amount") is not None]
    if not bh:
        return {}
    full, none, under = [], [], []
    for b in bh:
        pay, billed = b.get("payment") or 0, b["billed_amount"]
        if pay <= 0:
            none.append(b["month"])
        elif pay < billed - 1:
            under.append(b["month"])
        else:
            full.append(b["month"])
    out = {"billing_history_months_listed": len(bh), "months_fully_paid": full,
           "months_with_no_payment_recorded": none, "months_paid_less_than_billed": under,
           "average_billed_amount": round(sum(b["billed_amount"] for b in bh) / len(bh), 2),
           "total_billed_amount": round(sum(b["billed_amount"] for b in bh), 2)}
    cb = level1.get("current_bill")
    if isinstance(cb, (int, float)):
        amts = [b["billed_amount"] for b in bh] + [cb]
        out["average_billed_amount_including_current_bill"] = round(sum(amts) / len(amts), 2)
        out["months_in_that_average"] = len(amts)
    if prev_rows:
        last = prev_rows[-1]["month"]
        for b in bh:
            if b["month"] == last:
                out["previous_month_billed_amount"] = {"month": last, "units": prev_rows[-1]["units"],
                                                       "billed_amount": b["billed_amount"]}
    return out


def history_stats(level1: dict, ctx: dict) -> dict:
    """Authoritative history numbers computed in code (the model only explains them)."""
    cur_month = level1.get("bill_month") or ctx.get("current_month_in_history")
    hist = ctx.get("usage_history", [])
    prev = sorted((h for h in hist if h["month"] != cur_month), key=lambda h: h["month"])
    cur_units = level1.get("units_consumed")
    st = {"ranked_charge_and_tax_lines": ranked_lines(level1, ctx), "current_month": cur_month, "current_units": cur_units,
          "history_months_excluding_current": len(prev),
          "history_includes_current_month_row": len(prev) != len(hist)}
    if not prev:
        return st
    units = [h["units"] for h in prev]
    st["previous_months_units"] = {h["month"]: h["units"] for h in prev}
    st["avg_excluding_current"] = round(sum(units) / len(units), 2)
    st["count_above_200_excluding_current"] = sum(1 for u in units if u > 200)
    st["months_above_200"] = [h["month"] for h in prev if h["units"] > 200]
    st["highest_month"] = max(prev, key=lambda h: h["units"])
    st["lowest_month"] = min(prev, key=lambda h: h["units"])
    st["has_negative_values"] = any(u < 0 for u in units)
    last = prev[-1]  # most recent month before the current one
    st["previous_month"] = last
    if isinstance(cur_units, (int, float)):
        withc = units + [cur_units]
        st["avg_including_current"] = round(sum(withc) / len(withc), 2)
        st["count_above_200_including_current"] = st["count_above_200_excluding_current"] + (1 if cur_units > 200 else 0)
        st["months_including_current"] = len(withc)
        st["difference_vs_previous_month"] = round(cur_units - last["units"], 2)
        if last["units"]:
            st["pct_change_vs_previous_month"] = round((cur_units - last["units"]) / abs(last["units"]) * 100, 1)
    # seasons, trend, forecast and last-year comparison (computed here, never by the model)
    rows_inc = prev + ([{"month": cur_month, "units": cur_units}]
                       if cur_month and isinstance(cur_units, (int, float)) else [])
    summer, winter = {6, 7, 8}, {12, 1, 2}
    st["summer_jun_aug_previous_months"] = _season(prev, summer)
    st["winter_dec_feb_previous_months"] = _season(prev, winter)
    st["summer_minus_winter_previous_months"] = round(
        st["summer_jun_aug_previous_months"]["total"] - st["winter_dec_feb_previous_months"]["total"], 2)
    if len(rows_inc) != len(prev):
        st["summer_jun_aug_including_current"] = _season(rows_inc, summer)
        st["winter_dec_feb_including_current"] = _season(rows_inc, winter)
        st["summer_minus_winter_including_current"] = round(
            st["summer_jun_aug_including_current"]["total"] - st["winter_dec_feb_including_current"]["total"], 2)
    last3 = rows_inc[-3:]
    st["last_three_months"] = last3
    st["last_three_steps"] = [f"{a['month']} -> {b['month']}: {'up' if b['units'] > a['units'] else 'down' if b['units'] < a['units'] else 'flat'} "
                              f"{abs(round(b['units'] - a['units'], 2))} units" for a, b in zip(last3, last3[1:])]
    if cur_month:
        ly = next((h for h in prev if h["month"] == shift_month(cur_month, -12)), None)
        if ly:
            st["same_month_last_year"] = ly
            if isinstance(cur_units, (int, float)):
                st["difference_vs_same_month_last_year"] = round(cur_units - ly["units"], 2)
        nxt_ly = next((h for h in prev if h["month"] == shift_month(cur_month, -11)), None)
        st["forecast_next_month_estimates"] = {
            "average_of_previous_months": st["avg_excluding_current"],
            "average_of_last_three_months": round(sum(r["units"] for r in last3) / len(last3), 2),
            "same_month_last_year_for_next_month": nxt_ly}
    st.update(billing_stats(level1, ctx, cur_month, prev))
    pay_in, pay_after = level1.get("payable_within_due_date"), level1.get("payable_after_due_date")
    if isinstance(pay_in, (int, float)) and isinstance(pay_after, (int, float)):
        st["late_payment_extra"] = round(pay_after - pay_in, 2)
    cb, tt = level1.get("current_bill"), level1.get("total_taxes")
    if isinstance(cb, (int, float)) and isinstance(tt, (int, float)) and cb:
        st["tax_pct_of_current_bill"] = round(tt / cb * 100, 2)
    return st


def _fmt_questions(qs: list[dict]) -> str:
    return "\n".join(f"{q['question_id']}: {q['question']}" for q in qs)


def answer_questions(llm: LLM, image: Image, level1: dict, ctx: dict, qs: list[dict]) -> dict:
    """Return {question_id: answer} for one bill. Never raises; falls back per question."""
    context = json.dumps({"extracted_fields": level1, **ctx}, ensure_ascii=False)
    variables = build_variables(level1, ctx)

    # 1) plan calculations
    computed: dict = {}
    try:
        plan = llm.complete_json(
            prompts.PLAN_SYSTEM,
            prompts.PLAN_USER.format(context=context, questions=_fmt_questions(qs),
                                     variables=", ".join(sorted(variables))))
        for p in plan.get("plans", []):
            res = {}
            for c in p.get("computations") or []:
                try:
                    res[c["name"]] = safe_eval(c["expr"], variables)
                except Exception as e:
                    res[c.get("name", "?")] = f"could not compute ({e})"
            computed[p.get("question_id")] = {"interpretation": p.get("interpretation", ""),
                                              "results": res,
                                              "expressions": {c.get("name"): c.get("expr")
                                                              for c in p.get("computations") or []}}
    except Exception as e:
        log.warning("planning failed, answering without computed results: %s", e)

    computed["_authoritative_stats"] = history_stats(level1, ctx)

    # 2) write answers
    answers: dict[str, str] = {}
    try:
        out = llm.complete_json(
            prompts.ANSWER_SYSTEM,
            prompts.ANSWER_USER.format(context=context, questions=_fmt_questions(qs),
                                       computed=json.dumps(computed, ensure_ascii=False)),
            [image])
        for a in out.get("answers", []):
            if a.get("question_id") and str(a.get("answer", "")).strip():
                answers[a["question_id"]] = redact(str(a["answer"]).strip())
    except Exception as e:
        log.error("answer generation failed: %s", e)

    # 3) per-question fallback so no cell is ever empty
    for q in qs:
        if q["question_id"] in answers:
            continue
        try:
            out = llm.complete_json(
                prompts.ANSWER_SYSTEM,
                prompts.ANSWER_USER.format(context=context, questions=_fmt_questions([q]),
                                           computed=json.dumps(computed.get(q["question_id"], {}))),
                [image])
            answers[q["question_id"]] = redact(str(out["answers"][0]["answer"]).strip()) or NO_ANSWER
        except Exception:
            answers[q["question_id"]] = NO_ANSWER
    return answers