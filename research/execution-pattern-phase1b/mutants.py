"""Plausible wrong implementations of the phase 1b policy, one defect each.

The generator requires every mutant to fail at least two holdout cases. A mutant is
the reference logic with one switch turned; the switches name the trap.
"""
import datetime as dt
import math
import re

DEFECTS = (
    "suspended_as_not_active",   # rule 1: one reason for every non-active status
    "bool_is_int",               # rule 2: isinstance(x, int) accepts true/false
    "float_whole_is_int",        # rule 2: accepts 1000.0
    "lenient_dates",             # rule 3: date.fromisoformat alone (accepts 20260601)
    "minimum_inclusive",         # rule 4: rejects a remainder of exactly 500000
    "notice_before_minimum",     # rules 4/6 swapped
    "no_holidays",               # definitions: weekends only
    "fourth_monday_of_may",      # definitions: wrong spring holiday
    "holiday_substitution",      # definitions: weekend holiday moved to Monday
    "plain_following",           # rule 5: never rolls back at month end
    "always_preceding",          # rule 5: rolls back always
    "notice_on_requested_date",  # rule 6: counts to the unadjusted date
    "notice_calendar_days",      # rule 6: calendar days instead of business days
    "notice_includes_request_day",  # rule 6: counts the request date
    "same_notice_for_full",      # rule 6: 10 days for full repayment too
    "fee_on_or_before_end",      # rule 7: fee when settlement equals the end date
    "allowance_for_full",        # rule 7: full repayment gets the allowance
    "allowance_rounded",         # rule 7: 10% rounded half up, not down
    "allowance_ignores_prepaid", # rule 7: prepaid_this_year not deducted
    "rate_boundary_exclusive",   # rule 7: 2% at exactly 365 days
    "rate_from_requested_date",  # rule 7: days counted from the unadjusted date
    "half_up_rounding",          # rule 7: ties rounded up
    "truncate_fee",              # rule 7: fee rounded down
    "no_fee_cap",                # rule 7: no 250000 cap
    "rejection_keeps_remaining", # rejection shape: remaining filled in
)


def _holiday(day, d):
    if "no_holidays" in d:
        return False
    if (day.month, day.day) in {(1, 1), (5, 1), (12, 25), (12, 26)}:
        return True
    if "holiday_substitution" in d and day.weekday() == 0:
        for back in (1, 2):
            prev = day - dt.timedelta(days=back)
            if (prev.month, prev.day) in {(1, 1), (5, 1), (12, 25), (12, 26)}:
                return True
    if day.weekday() != 0:
        return False
    if day.month == 5:
        if "fourth_monday_of_may" in d:
            return 22 <= day.day <= 28
        return (day + dt.timedelta(days=7)).month == 6
    return day.month == 8 and day.day <= 7


def _open(day, d):
    return day.weekday() < 5 and not _holiday(day, d)


def _adjust(day, d):
    if _open(day, d):
        return day
    step = dt.timedelta(days=1)
    after = day + step
    while not _open(after, d):
        after += step
    if "plain_following" in d or (after.month == day.month and "always_preceding" not in d):
        return after
    before = day - step
    while not _open(before, d):
        before -= step
    return before


def _date(value, d):
    if "lenient_dates" in d:
        return dt.date.fromisoformat(value)
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError(value)
    return dt.date.fromisoformat(value)


def _notice(start, end, d):
    if "notice_calendar_days" in d:
        return (end - start).days
    day = start if "notice_includes_request_day" in d else start + dt.timedelta(days=1)
    count = 0
    while day <= end:
        count += _open(day, d)
        day += dt.timedelta(days=1)
    return count


def _round(value, d):  # value = numerator / 100 as a pair
    numerator = value
    if "truncate_fee" in d:
        return numerator // 100
    if "half_up_rounding" in d:
        return (numerator + 50) // 100
    return round(numerator / 100)


def evaluate(request, defects):
    d = set(defects)
    keep = "rejection_keeps_remaining" in d

    def reject(reason, remaining=None):
        return {"status": "REJECTED", "reason": reason, "settlement_date": None, "fee_cents": None,
                "remaining_principal_cents": remaining if keep else None}

    status = request["loan_status"]
    if status == "SUSPENDED" and "suspended_as_not_active" not in d:
        return reject("LOAN_SUSPENDED")
    if status != "ACTIVE":
        return reject("LOAN_NOT_ACTIVE")
    amount, outstanding = request["requested_principal_cents"], request["outstanding_principal_cents"]
    if "bool_is_int" in d:
        is_int = isinstance(amount, int)
    elif "float_whole_is_int" in d:
        is_int = type(amount) is int or (type(amount) is float and math.isfinite(amount) and amount.is_integer())
    else:
        is_int = type(amount) is int
    if not is_int or not 0 < amount <= outstanding:
        return reject("INVALID_AMOUNT")
    amount = int(amount)
    try:
        requested_on = _date(request["request_date"], d)
        wanted = _date(request["requested_settlement_date"], d)
        fixed_end = _date(request["fixed_rate_end_date"], d)
    except (ValueError, TypeError):
        return reject("INVALID_DATE")
    remaining = outstanding - amount
    full = remaining == 0
    settlement = _adjust(wanted, d)
    notice_end = wanted if "notice_on_requested_date" in d else settlement
    need = 10 if (not full or "same_notice_for_full" in d) else 20
    if "notice_calendar_days" in d:
        need = 14 if need == 10 else 28
    notice_ok = _notice(requested_on, notice_end, d) >= need
    low = (0 < remaining <= 500000) if "minimum_inclusive" in d else (0 < remaining < 500000)
    if "notice_before_minimum" in d:
        if not notice_ok:
            return reject("NOTICE_TOO_SHORT", remaining)
        if low:
            return reject("REMAINING_BELOW_MINIMUM", remaining)
    else:
        if low:
            return reject("REMAINING_BELOW_MINIMUM", remaining)
        if not notice_ok:
            return reject("NOTICE_TOO_SHORT", remaining)
    fee = 0
    charged = settlement <= fixed_end if "fee_on_or_before_end" in d else settlement < fixed_end
    if charged:
        original = request["original_principal_cents"]
        ten = (original + 5) // 10 if "allowance_rounded" in d else original // 10
        prepaid = 0 if "allowance_ignores_prepaid" in d else request["prepaid_this_year_cents"]
        allowance = max(0, ten - prepaid) if (not full or "allowance_for_full" in d) else 0
        chargeable = max(0, amount - allowance)
        start = wanted if "rate_from_requested_date" in d else settlement
        days = (fixed_end - start).days
        low_rate = days < 365 if "rate_boundary_exclusive" in d else days <= 365
        fee = _round(chargeable * (1 if low_rate else 2), d)
        if "no_fee_cap" not in d:
            fee = min(250000, fee)
    return {"status": "SCHEDULED", "reason": None, "settlement_date": settlement.isoformat(),
            "fee_cents": fee, "remaining_principal_cents": remaining}


def implementations():
    for name in DEFECTS:
        yield name, (lambda request, name=name: evaluate(request, (name,)))
