"""W3 reference implementation A: four operations of one servicing module.

`evaluate` is the phase 1b quote (policy v2). The other three are new. Calendar and date
rules come from phase 1b's oracle.py. This file is also arm R for W3: run as a candidate,
it needs only the standard library, so the phase 1b reference is inlined below.
"""
import datetime as dt
from fractions import Fraction
import re

HOLIDAY_DAYS = {(1, 1), (5, 1), (12, 25), (12, 26)}


def _holiday(day):
    if (day.month, day.day) in HOLIDAY_DAYS:
        return True
    if day.weekday() != 0:
        return False
    if day.month == 5 and (day + dt.timedelta(days=7)).month == 6:
        return True
    return day.month == 8 and day.day <= 7


def business_day(day):
    return day.weekday() < 5 and not _holiday(day)


def adjust(day):
    if business_day(day):
        return day
    after = day + dt.timedelta(days=1)
    while not business_day(after):
        after += dt.timedelta(days=1)
    if after.month == day.month:
        return after
    before = day - dt.timedelta(days=1)
    while not business_day(before):
        before -= dt.timedelta(days=1)
    return before


def business_days_between(start, end):
    count, day = 0, start + dt.timedelta(days=1)
    while day <= end:
        count += business_day(day)
        day += dt.timedelta(days=1)
    return count


def _date(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError(value)
    return dt.date.fromisoformat(value)


def _int(value):
    return type(value) is int


def evaluate(request):
    def reject(reason):
        return {"status": "REJECTED", "reason": reason, "settlement_date": None,
                "fee_cents": None, "remaining_principal_cents": None}

    status = request["loan_status"]
    if status == "SUSPENDED":
        return reject("LOAN_SUSPENDED")
    if status != "ACTIVE":
        return reject("LOAN_NOT_ACTIVE")
    amount, outstanding = request["requested_principal_cents"], request["outstanding_principal_cents"]
    if type(amount) is not int or not 0 < amount <= outstanding:
        return reject("INVALID_AMOUNT")
    try:
        requested_on = _date(request["request_date"])
        wanted = _date(request["requested_settlement_date"])
        fixed_end = _date(request["fixed_rate_end_date"])
    except ValueError:
        return reject("INVALID_DATE")
    remaining = outstanding - amount
    if 0 < remaining < 500000:
        return reject("REMAINING_BELOW_MINIMUM")
    settlement = adjust(wanted)
    full = remaining == 0
    if business_days_between(requested_on, settlement) < (20 if full else 10):
        return reject("NOTICE_TOO_SHORT")
    fee = 0
    if settlement < fixed_end:
        allowance = 0 if full else max(0, request["original_principal_cents"] // 10 - request["prepaid_this_year_cents"])
        chargeable = max(0, amount - allowance)
        rate_bp = 100 if (fixed_end - settlement).days <= 365 else 200
        fee = min(250000, round(chargeable * rate_bp / 10000))
    return {"status": "SCHEDULED", "reason": None, "settlement_date": settlement.isoformat(),
            "fee_cents": fee, "remaining_principal_cents": remaining}


def earliest_settlement(request):
    try:
        start = _date(request["request_date"])
    except ValueError:
        return {"status": "REJECTED", "reason": "INVALID_DATE", "date": None}
    repayment = request["repayment"]
    if repayment not in ("PARTIAL", "FULL"):
        return {"status": "REJECTED", "reason": "INVALID_REPAYMENT", "date": None}
    need, day, count = (10 if repayment == "PARTIAL" else 20), start, 0
    while count < need:
        day += dt.timedelta(days=1)
        count += business_day(day)
    return {"status": "OK", "reason": None, "date": day.isoformat()}


def payoff(request):
    def reject(reason):
        return {"status": "REJECTED", "reason": reason, "interest_cents": None, "total_cents": None}

    principal, rate, fee = request["principal_cents"], request["annual_rate_bp"], request["fee_cents"]
    if not (_int(principal) and _int(rate) and _int(fee)) or principal < 0 or fee < 0 or not 0 <= rate <= 2000:
        return reject("INVALID_AMOUNT")
    try:
        last = _date(request["last_payment_date"])
        settle = _date(request["settlement_date"])
    except ValueError:
        return reject("INVALID_DATE")
    if settle < last:
        return reject("INVALID_PERIOD")
    interest = round(Fraction(principal * rate * (settle - last).days, 3_650_000))
    return {"status": "OK", "reason": None, "interest_cents": interest, "total_cents": principal + interest + fee}


def statement_line(request):
    amount, label = request["amount_cents"], request["label"]
    try:
        day = _date(request["date"])
    except ValueError:
        return {"line": None, "reason": "INVALID_DATE"}
    if not _int(amount):
        return {"line": None, "reason": "INVALID_AMOUNT"}
    if not isinstance(label, str):
        return {"line": None, "reason": "INVALID_LABEL"}
    whole, cents = divmod(abs(amount), 100)
    text = ("-" if amount < 0 else "") + f"{whole:,}".replace(",", ".") + f",{cents:02d}"
    return {"line": f"{day:%d.%m.%Y}  {label[:24]:<24}  {text:>14}", "reason": None}
