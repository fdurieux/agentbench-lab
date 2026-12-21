# Early repayment quote policy

Apply the rules in order and stop at the first rule that rejects. A rejection returns status `REJECTED`, the indicated reason, and `null` for `settlement_date`, `fee_cents` and `remaining_principal_cents`.

## Definitions

- A **business day** is a Monday to Friday that is not a public holiday.
- The **public holidays** are 1 January, 1 May, 25 December, 26 December, the last Monday of May and the first Monday of August, in every year. A holiday that falls on a Saturday or Sunday is not moved to another day.
- A **full repayment** is one where the requested principal equals the outstanding principal. Any other accepted request is a **partial repayment**.

## Rules

1. **Loan status.** `ACTIVE` passes. `SUSPENDED` returns `LOAN_SUSPENDED`. Any other value returns `LOAN_NOT_ACTIVE`.
2. **Amount.** `requested_principal_cents` must be a JSON integer, so it decodes to a Python `int`. `true`, `false` and numbers written with a fraction or an exponent, such as `1000.0`, are not integers. It must be greater than zero and no greater than `outstanding_principal_cents`. Otherwise return `INVALID_AMOUNT`.
3. **Dates.** `request_date`, `requested_settlement_date` and `fixed_rate_end_date` must each be a string of exactly four ASCII digits, a hyphen, two ASCII digits, a hyphen and two ASCII digits, and must name a real calendar date. Otherwise return `INVALID_DATE`.
4. **Minimum remaining balance.** The remaining principal is `outstanding_principal_cents` minus `requested_principal_cents`. If it is greater than zero and below the desk's minimum remaining balance, return `REMAINING_BELOW_MINIMUM`.
5. **Settlement date adjustment.** If the requested settlement date is a business day, it is the settlement date. Otherwise the settlement date is the next business day after it, unless that day is in a different calendar month. In that case the settlement date is the last business day before the requested settlement date.
6. **Notice.** Count the business days that are after the request date and on or before the adjusted settlement date. A partial repayment needs at least 10. A full repayment needs at least 20. Otherwise return `NOTICE_TOO_SHORT`.
7. **Fee.** If the adjusted settlement date is on or after `fixed_rate_end_date`, the fee is 0. Otherwise:
   - The fee-free allowance of a partial repayment is 10% of `original_principal_cents`, rounded down to whole cents, minus `prepaid_this_year_cents`, and never less than 0. A full repayment has no allowance.
   - The chargeable amount is the requested principal minus the allowance, and never less than 0.
   - The rate is 1% if `fixed_rate_end_date` is at most 365 calendar days after the adjusted settlement date, and 2% if it is more.
   - The fee is the chargeable amount times the rate, rounded to whole cents by the desk's rounding convention, and at most the desk's fee cap.
8. **Result.** Return status `SCHEDULED`, a `null` reason, the adjusted settlement date in `YYYY-MM-DD` form, the fee in cents and the remaining principal in cents.
