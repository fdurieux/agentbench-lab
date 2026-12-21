"""W3 reference implementation B, written apart from w3_oracle.py.

Reuses phase 1b's independent.py (day numbers, no datetime) for the quote and the calendar.
"""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "phase1b_independent_w3", Path(__file__).resolve().parents[1] / "execution-pattern-phase1b" / "independent.py")
_b = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_b)

evaluate = _b.evaluate


def _whole(v):
    return isinstance(v, int) and not isinstance(v, bool)


def earliest_settlement(r):
    n = _b._parse(r["request_date"])
    if n is None:
        return dict(status="REJECTED", reason="INVALID_DATE", date=None)
    if r["repayment"] == "PARTIAL":
        left = 10
    elif r["repayment"] == "FULL":
        left = 20
    else:
        return dict(status="REJECTED", reason="INVALID_REPAYMENT", date=None)
    while left:
        n += 1
        if not _b._closed(n):
            left -= 1
    return dict(status="OK", reason=None, date=_b._fmt(n))


def payoff(r):
    def no(reason):
        return dict(status="REJECTED", reason=reason, interest_cents=None, total_cents=None)

    p, bp, fee = r["principal_cents"], r["annual_rate_bp"], r["fee_cents"]
    if not all(_whole(v) for v in (p, bp, fee)) or p < 0 or fee < 0 or bp < 0 or bp > 2000:
        return no("INVALID_AMOUNT")
    a, b = _b._parse(r["last_payment_date"]), _b._parse(r["settlement_date"])
    if a is None or b is None:
        return no("INVALID_DATE")
    if b < a:
        return no("INVALID_PERIOD")
    q, rem = divmod(p * bp * (b - a), 3650000)
    if 2 * rem > 3650000 or (2 * rem == 3650000 and q % 2):
        q += 1
    return dict(status="OK", reason=None, interest_cents=q, total_cents=p + q + fee)


def statement_line(r):
    n = _b._parse(r["date"])
    if n is None:
        return dict(line=None, reason="INVALID_DATE")
    c = r["amount_cents"]
    if not _whole(c):
        return dict(line=None, reason="INVALID_AMOUNT")
    if type(r["label"]) is not str:
        return dict(line=None, reason="INVALID_LABEL")
    digits = str(abs(c) // 100)
    groups = []
    while len(digits) > 3:
        groups.insert(0, digits[-3:])
        digits = digits[:-3]
    groups.insert(0, digits)
    amount = ("-" if c < 0 else "") + ".".join(groups) + "," + str(abs(c) % 100).zfill(2)
    y, m, d = _b._civil(n)
    label = r["label"][:24]
    return dict(line="%02d.%02d.%04d  %s%s  %s" % (d, m, y, label, " " * (24 - len(label)), amount.rjust(14)),
                reason=None)
