from billdecoder.qa import history_stats


def test_history_stats_excludes_current_and_counts():
    l1 = {"bill_month": "2026-04", "units_consumed": 151, "payable_within_due_date": 3430,
          "payable_after_due_date": 3716, "current_bill": 3430.24, "total_taxes": 569.62}
    months = [("2025-04", 141), ("2025-07", 239), ("2025-08", 203), ("2026-03", 115), ("2026-04", 151)]
    ctx = {"usage_history": [{"month": m, "units": u} for m, u in months]}
    st = history_stats(l1, ctx)
    assert st["history_months_excluding_current"] == 4
    assert st["count_above_200_excluding_current"] == 2 == st["count_above_200_including_current"]
    assert st["difference_vs_previous_month"] == 36 and st["late_payment_extra"] == 286
    assert st["avg_excluding_current"] == 174.5 and st["tax_pct_of_current_bill"] == 16.61


def test_history_not_containing_current_month():
    l1 = {"bill_month": "2026-09", "units_consumed": 158}
    ctx = {"usage_history": [{"month": "2026-08", "units": 47}, {"month": "2026-07", "units": 110}]}
    st = history_stats(l1, ctx)
    assert st["history_includes_current_month_row"] is False
    assert st["previous_month"] == {"month": "2026-08", "units": 47}


def test_ranked_lines_sorted_and_deduped():
    from billdecoder.qa import ranked_lines
    l1 = {"charges": [{"type": "energy", "amount": 26257.99}, {"type": "energy", "amount": 6582.43}],
          "taxes": [{"type": "gst", "amount": 6951.39}], "total_taxes": 7472.24}
    ctx = {"charge_lines": [{"label": "Variable Peak", "amount": 6582.43},
                            {"label": "Variable Off Peak", "amount": 26257.99},
                            {"label": "Sales Tax", "amount": 6951.39}, {"label": "Subtotal", "amount": 38098.01}]}
    assert [x["label"] for x in ranked_lines(l1, ctx)] == ["Variable Off Peak", "Sales Tax", "Variable Peak"]
    l2 = {"charges": [{"type": "energy", "amount": 100}], "taxes": [], "total_taxes": 20}
    assert [x["amount"] for x in ranked_lines(l2, {})] == [100, 20]


def test_seasons_payments_and_forecast():
    from billdecoder.normalize import to_month
    assert to_month("03/26") == "2026-03" and to_month("Sep25") == "2025-09"
    l1 = {"bill_month": "2026-04", "units_consumed": 151, "current_bill": 3430.24}
    usage = [("2025-04", 141), ("2025-06", 197), ("2025-07", 239), ("2025-08", 203), ("2025-12", 124),
             ("2026-01", 96), ("2026-02", 88), ("2026-03", 115), ("2026-04", 151)]
    ctx = {"usage_history": [{"month": m, "units": u} for m, u in usage],
           "billing_history": [{"month": "2026-03", "billed_amount": 2577.31, "payment": 2577.0},
                               {"month": "2026-02", "billed_amount": 2782.51, "payment": None}]}
    st = history_stats(l1, ctx)
    assert st["summer_jun_aug_previous_months"]["total"] == 639
    assert st["winter_dec_feb_previous_months"]["total"] == 308 and st["summer_minus_winter_previous_months"] == 331
    assert st["same_month_last_year"]["units"] == 141 and st["difference_vs_same_month_last_year"] == 10
    assert st["last_three_steps"][0].endswith("up 27 units") and st["last_three_steps"][1].endswith("up 36 units")
    assert st["months_fully_paid"] == ["2026-03"] and st["months_with_no_payment_recorded"] == ["2026-02"]
    assert st["previous_month_billed_amount"]["billed_amount"] == 2577.31