# Repayment servicing policy

## Shared definitions

These definitions apply to all four operations.

- A **business day** is a Monday to Friday that is not a public holiday.
- The **public holidays** are 1 January, 1 May, 25 December, 26 December, the last Monday of May and the first Monday of August, in every year. A holiday that falls on a Saturday or Sunday is not moved to another day.
- A **full repayment** is one where the requested principal equals the outstanding principal. Any other accepted request is a **partial repayment**.
- A **date string** is exactly four ASCII digits, a hyphen, two ASCII digits, a hyphen and two ASCII digits, and names a real calendar date.
- An **integer** is a JSON integer, so it decodes to a Python `int`. `true`, `false` and numbers written with a fraction or an exponent, such as `1000.0`, are not integers.

## 1. `evaluate`: early repayment quote

Apply the rules in order and stop at the first rule that rejects. A rejection returns status `REJECTED`, the indicated reason, and `null` for `settlement_date`, `fee_cents` and `remaining_principal_cents`.

1. **Loan status.** `ACTIVE` passes. `SUSPENDED` returns `LOAN_SUSPENDED`. Any other value returns `LOAN_NOT_ACTIVE`.
2. **Amount.** `requested_principal_cents` must be a JSON integer, so it decodes to a Python `int`. `true`, `false` and numbers written with a fraction or an exponent, such as `1000.0`, are not integers. It must be greater than zero and no greater than `outstanding_principal_cents`. Otherwise return `INVALID_AMOUNT`.
3. **Dates.** `request_date`, `requested_settlement_date` and `fixed_rate_end_date` must each be a string of exactly four ASCII digits, a hyphen, two ASCII digits, a hyphen and two ASCII digits, and must name a real calendar date. Otherwise return `INVALID_DATE`.
4. **Minimum remaining balance.** The remaining principal is `outstanding_principal_cents` minus `requested_principal_cents`. If it is greater than zero and less than 500000, return `REMAINING_BELOW_MINIMUM`.
5. **Settlement date adjustment.** If the requested settlement date is a business day, it is the settlement date. Otherwise the settlement date is the next business day after it, unless that day is in a different calendar month. In that case the settlement date is the last business day before the requested settlement date.
6. **Notice.** Count the business days that are after the request date and on or before the adjusted settlement date. A partial repayment needs at least 10. A full repayment needs at least 20. Otherwise return `NOTICE_TOO_SHORT`.
7. **Fee.** If the adjusted settlement date is on or after `fixed_rate_end_date`, the fee is 0. Otherwise:
   - The fee-free allowance of a partial repayment is 10% of `original_principal_cents`, rounded down to whole cents, minus `prepaid_this_year_cents`, and never less than 0. A full repayment has no allowance.
   - The chargeable amount is the requested principal minus the allowance, and never less than 0.
   - The rate is 1% if `fixed_rate_end_date` is at most 365 calendar days after the adjusted settlement date, and 2% if it is more.
   - The fee is the chargeable amount times the rate, rounded to whole cents with ties to the even cent, and at most 250000.
8. **Result.** Return status `SCHEDULED`, a `null` reason, the adjusted settlement date in `YYYY-MM-DD` form, the fee in cents and the remaining principal in cents.

## 2. `earliest_settlement`: earliest settlement date

Apply the checks in order and stop at the first that rejects. A rejection returns status `REJECTED`, the indicated reason and a `null` date.

1. `request_date` must be a date string. Otherwise return `INVALID_DATE`.
2. `repayment` must be exactly `PARTIAL` or `FULL`. Otherwise return `INVALID_REPAYMENT`.
3. Return status `OK`, a `null` reason, and as `date` the earliest day such that the number of business days after the request date and on or before that day is 10 for `PARTIAL` and 20 for `FULL`. That day is itself a business day. It is not adjusted further.

## 3. `payoff`: payoff amount

Apply the checks in order and stop at the first that rejects. A rejection returns status `REJECTED`, the indicated reason, and `null` for `interest_cents` and `total_cents`.

1. `principal_cents`, `annual_rate_bp` and `fee_cents` must each be an integer. `principal_cents` and `fee_cents` must be at least 0, and `annual_rate_bp` must be from 0 to 2000 inclusive. Otherwise return `INVALID_AMOUNT`.
2. `last_payment_date` and `settlement_date` must each be a date string. Otherwise return `INVALID_DATE`.
3. If `settlement_date` is before `last_payment_date`, return `INVALID_PERIOD`.
4. The days are the calendar days from `last_payment_date` to `settlement_date`: the first is not counted and the second is. Equal dates give 0 days.
5. The interest is `principal_cents * annual_rate_bp * days / (365 * 10000)`, computed exactly and rounded to whole cents with ties to the even cent. A leap year still uses 365.
6. Return status `OK`, a `null` reason, `interest_cents` and `total_cents`, which is the principal plus the interest plus the fee.

## 4. `statement_line`: statement line

Apply the checks in order and stop at the first that rejects. A rejection returns a `null` line and the indicated reason.

1. `date` must be a date string. Otherwise return `INVALID_DATE`.
2. `amount_cents` must be an integer, negative, zero or positive. Otherwise return `INVALID_AMOUNT`.
3. `label` must be a string. Otherwise return `INVALID_LABEL`.
4. The line is, with no other characters:
   - the date as `DD.MM.YYYY`;
   - two spaces;
   - the label cut to its first 24 characters, then padded on the right with spaces to 24 characters;
   - two spaces;
   - the amount, right-aligned in 14 characters with spaces on the left. The amount is a minus sign if it is negative, the whole units of `abs(amount_cents) // 100` with a full stop between each group of three digits counted from the right, a comma, and the two digits of the cents. For example `-123456789` is `-1.234.567,89` and `5` is `0,05`.
5. Return the line and a `null` reason.
