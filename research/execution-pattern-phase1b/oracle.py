"""Reference implementation A of the phase 1b policy (spec/policy.md), datetime based."""
import datetime as dt
import re

HOLIDAY_DAYS = {(1, 1), (5, 1), (12, 25), (12, 26)}
MINIMUM_REMAINING = 500000
FEE_CAP = 250000


def _holiday(day):
    if (day.month, day.day) in HOLIDAY_DAYS:
        return True
    if day.weekday() != 0:
        return False
    if day.month == 5 and (day + dt.timedelta(days=7)).month == 6:
        return True  # last Monday of May
    return day.month == 8 and day.day <= 7  # first Monday of August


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
    """Business days d with start < d <= end."""
    count, day = 0, start + dt.timedelta(days=1)
    while day <= end:
        count += business_day(day)
        day += dt.timedelta(days=1)
    return count


def _date(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError(value)
    return dt.date.fromisoformat(value)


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
    if 0 < remaining < MINIMUM_REMAINING:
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
        fee = min(FEE_CAP, round(chargeable * rate_bp / 10000))
    return {"status": "SCHEDULED", "reason": None, "settlement_date": settlement.isoformat(),
            "fee_cents": fee, "remaining_principal_cents": remaining}
