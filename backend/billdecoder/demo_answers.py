"""Answers to the standard questions computed straight from a bill's stats, with no model call.

Used by the sample bills when no model is configured, so the app can be tried without an API key.
"""
from .questions import QUESTIONS


def _m(n):
    return f"Rs {n:,.0f}" if float(n).is_integer() else f"Rs {n:,.2f}"


def _name(ym: str) -> str:
    names = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
             "October", "November", "December"]
    return f"{names[int(ym[5:7]) - 1]} {ym[:4]}"


def answer(question: str, level1: dict, stats: dict) -> str | None:
    """Return a computed answer for one of the standard questions, or None if it is not one of them."""
    q = QUESTIONS
    cur = stats.get("current_units")
    if question == q[0]:
        neg = stats.get("has_negative_values")
        return ("Some months in the usage history are negative, which points to a net-metered (solar) connection."
                if neg else "This is a standard connection. No month in the usage history is negative, and net-metered bills show exported units as negatives.")
    if question == q[1] and stats.get("highest_month"):
        h = stats["highest_month"]
        return f"{_name(h['month'])} had the highest usage in the history shown, with {h['units']:g} units."
    if question == q[3]:
        extra, a = stats.get("late_payment_extra"), level1.get("payable_after_due_date")
        if extra is None:
            return "This bill does not print an amount payable after the due date."
        if not extra:
            return "No late payment surcharge is printed on this bill."
        return f"Paying late adds {_m(extra)}, so the amount becomes {_m(a)} instead of {_m(level1['payable_within_due_date'])}."
    if question == q[4] and stats.get("same_month_last_year") and cur is not None:
        ly, d = stats["same_month_last_year"], stats["difference_vs_same_month_last_year"]
        return (f"{'More' if d > 0 else 'Fewer' if d < 0 else 'The same'}: {cur:g} units now against {ly['units']:g} in "
                f"{_name(ly['month'])}" + (f", a difference of {abs(d):g} units." if d else "."))
    if question == q[5] and "avg_excluding_current" in stats and cur is not None:
        a = stats["avg_excluding_current"]
        return (f"Your average over the earlier months is {a:g} units. This month's {cur:g} units is "
                f"{abs(cur - a):.1f} units {'above' if cur > a else 'below'} that average.")
    if question == q[8] and stats.get("last_three_steps"):
        return "Over the last three months: " + "; ".join(stats["last_three_steps"]) + "."
    if question == q[9] and stats.get("forecast_next_month_estimates"):
        f = stats["forecast_next_month_estimates"]
        return (f"This is an estimate: around {f['average_of_previous_months']:.0f} units if you follow your usual average, or "
                f"{f['average_of_last_three_months']:.0f} units if the last three months continue.")
    if question == q[11] and level1.get("current_bill") is not None and cur and stats.get("previous_month"):
        est = level1["current_bill"] / cur * stats["previous_month"]["units"]
        return (f"This is an estimate: about {_m(round(est))}, using this month's average cost of "
                f"{level1['current_bill'] / cur:.1f} rupees per unit on last month's {stats['previous_month']['units']:g} units. "
                "Rates and adjustments can change.")
    return None


DEMO_FALLBACK = ("Sample bills answer the suggested questions about numbers without a model. "
                 "Upload your own bill with a model configured to ask anything.")
