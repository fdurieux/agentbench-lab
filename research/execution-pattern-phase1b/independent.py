"""Reference implementation B of the phase 1b policy, written apart from oracle.py.

No datetime: civil dates become day numbers (Howard Hinnant's days_from_civil), and
rounding uses integer arithmetic only.
"""


def _days(y, m, d):
    y -= m <= 2
    era = (y if y >= 0 else y - 399) // 400
    yoe = y - era * 400
    doy = (153 * (m + (-3 if m > 2 else 9)) + 2) // 5 + d - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468


def _civil(z):
    z += 719468
    era = (z if z >= 0 else z - 146096) // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    y = yoe + era * 400
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    d = doy - (153 * mp + 2) // 5 + 1
    m = mp + 3 if mp < 10 else mp - 9
    return y + (m <= 2), m, d


def _leap(y):
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)


def _parse(s):
    if type(s) is not str or len(s) != 10 or s[4] != "-" or s[7] != "-":
        return None
    parts = (s[0:4], s[5:7], s[8:10])
    if not all(len(p) and all(c in "0123456789" for c in p) for p in parts):
        return None
    y, m, d = (int(p) for p in parts)
    lengths = [31, 29 if _leap(y) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    if y < 1 or not 1 <= m <= 12 or not 1 <= d <= lengths[m - 1]:
        return None
    return _days(y, m, d)


def _weekday(n):  # 0 = Monday; day 0 (1970-01-01) was a Thursday
    return (n + 3) % 7


def _closed(n):
    if _weekday(n) >= 5:
        return True
    y, m, d = _civil(n)
    if (m, d) in ((1, 1), (5, 1), (12, 25), (12, 26)):
        return True
    if _weekday(n) == 0 and m == 5 and d >= 25:
        return True
    return _weekday(n) == 0 and m == 8 and d <= 7


def _fmt(n):
    y, m, d = _civil(n)
    return "%04d-%02d-%02d" % (y, m, d)


def evaluate(r):
    def no(reason):
        return dict(status="REJECTED", reason=reason, settlement_date=None, fee_cents=None,
                    remaining_principal_cents=None)

    if r["loan_status"] != "ACTIVE":
        return no("LOAN_SUSPENDED" if r["loan_status"] == "SUSPENDED" else "LOAN_NOT_ACTIVE")
    p, o = r["requested_principal_cents"], r["outstanding_principal_cents"]
    if isinstance(p, bool) or not isinstance(p, int) or p <= 0 or p > o:
        return no("INVALID_AMOUNT")
    a, w, f = (_parse(r[k]) for k in ("request_date", "requested_settlement_date", "fixed_rate_end_date"))
    if a is None or w is None or f is None:
        return no("INVALID_DATE")
    left = o - p
    if left and left < 500000:
        return no("REMAINING_BELOW_MINIMUM")
    s = w
    if _closed(s):
        s = w + 1
        while _closed(s):
            s += 1
        if _civil(s)[1] != _civil(w)[1]:
            s = w - 1
            while _closed(s):
                s -= 1
    notice = sum(not _closed(n) for n in range(a + 1, s + 1))
    if notice < (10 if left else 20):
        return no("NOTICE_TOO_SHORT")
    fee = 0
    if s < f:
        free = max(0, r["original_principal_cents"] // 10 - r["prepaid_this_year_cents"]) if left else 0
        base = max(0, p - free) * (1 if f - s <= 365 else 2)
        q, rem = divmod(base, 100)
        if rem > 50 or (rem == 50 and q % 2):
            q += 1
        fee = min(q, 250000)
    return dict(status="SCHEDULED", reason=None, settlement_date=_fmt(s), fee_cents=fee,
                remaining_principal_cents=left)
