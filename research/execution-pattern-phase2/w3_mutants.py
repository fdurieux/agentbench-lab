"""Single-defect wrong implementations of W3's three new operations.

Each takes the request and returns the wrong output; they are built from w3_oracle.py's
own pieces so only the named defect differs.
"""
import datetime as dt
import importlib.util
from fractions import Fraction
from pathlib import Path


def _oracle():
    spec = importlib.util.spec_from_file_location("w3_oracle_for_mutants", Path(__file__).with_name("w3_oracle.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


O = _oracle()


def _earliest(request, include_start=False, calendar=False, same_need=False, no_holidays=False):
    try:
        start = O._date(request["request_date"])
    except ValueError:
        return {"status": "REJECTED", "reason": "INVALID_DATE", "date": None}
    if request["repayment"] not in ("PARTIAL", "FULL"):
        return {"status": "REJECTED", "reason": "INVALID_REPAYMENT", "date": None}
    need = 10 if request["repayment"] == "PARTIAL" or same_need else 20
    if calendar:
        return {"status": "OK", "reason": None, "date": (start + dt.timedelta(days=need)).isoformat()}
    day = start - dt.timedelta(days=1) if include_start else start
    count = 0
    while count < need:
        day += dt.timedelta(days=1)
        count += (day.weekday() < 5) if no_holidays else O.business_day(day)
    return {"status": "OK", "reason": None, "date": day.isoformat()}


def _payoff(request, half_up=False, inclusive=False, basis=365, no_fee=False, no_period=False):
    principal, rate, fee = request["principal_cents"], request["annual_rate_bp"], request["fee_cents"]
    base = O.payoff(request)
    if base["reason"] not in (None, "INVALID_PERIOD"):
        return base
    if base["reason"] == "INVALID_PERIOD" and not no_period:
        return base
    days = (O._date(request["settlement_date"]) - O._date(request["last_payment_date"])).days + inclusive
    value = Fraction(principal * rate * days, basis * 10000)
    interest = (value.numerator * 2 + value.denominator) // (2 * value.denominator) if half_up else round(value)
    return {"status": "OK", "reason": None, "interest_cents": interest,
            "total_cents": principal + interest + (0 if no_fee else fee)}


def _line(request, thousands=".", decimal=",", width=14, truncate=True, iso=False, bool_ok=False):
    amount, label = request["amount_cents"], request["label"]
    try:
        day = O._date(request["date"])
    except ValueError:
        return {"line": None, "reason": "INVALID_DATE"}
    if not (type(amount) is int or (bool_ok and isinstance(amount, int))):
        return {"line": None, "reason": "INVALID_AMOUNT"}
    if not isinstance(label, str):
        return {"line": None, "reason": "INVALID_LABEL"}
    amount = int(amount)
    whole, cents = divmod(abs(amount), 100)
    text = ("-" if amount < 0 else "") + f"{whole:,}".replace(",", thousands) + f"{decimal}{cents:02d}"
    shown = label[:24] if truncate else label
    stamp = day.isoformat() if iso else f"{day:%d.%m.%Y}"
    return {"line": f"{stamp}  {shown:<24}  {text:>{width}}", "reason": None}


MUTANTS = {
    "earliest_settlement": {
        "earliest_counts_request_day": lambda r: _earliest(r, include_start=True),
        "earliest_calendar_days": lambda r: _earliest(r, calendar=True),
        "earliest_same_need_for_full": lambda r: _earliest(r, same_need=True),
        "earliest_no_holidays": lambda r: _earliest(r, no_holidays=True),
    },
    "payoff": {
        "payoff_half_up": lambda r: _payoff(r, half_up=True),
        "payoff_inclusive_days": lambda r: _payoff(r, inclusive=True),
        "payoff_360_basis": lambda r: _payoff(r, basis=360),
        "payoff_without_fee": lambda r: _payoff(r, no_fee=True),
        "payoff_no_period_check": lambda r: _payoff(r, no_period=True),
    },
    "statement_line": {
        "line_comma_thousands": lambda r: _line(r, thousands=",", decimal="."),
        "line_no_truncation": lambda r: _line(r, truncate=False),
        "line_iso_date": lambda r: _line(r, iso=True),
        "line_width_12": lambda r: _line(r, width=12),
        "line_bool_amount": lambda r: _line(r, bool_ok=True),
    },
}
