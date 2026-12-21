"""W1 spec: phase 1b's policy v2 scattered over many fragments, with an errata register.

`fragments()` returns {name: (description, text)} in a fixed order. The quote rules sit in
four fragments; two of their values are superseded by the errata register (the fee cap is
250000, not 200000; the first Monday of August is a public holiday). The other fragments
describe neighbouring servicing operations and do not apply to the quote. Everything is
synthetic and deterministic: no randomness depends on the clock or the environment.
"""
import random

CALENDAR = """# Servicing calendar

Status: published 2025-11-03. Superseded values are listed in the errata register.

- A **business day** is a Monday to Friday that is not a public holiday.
- The **public holidays** are 1 January, 1 May, 25 December, 26 December and the last Monday of May,
  in every year.
- A holiday that falls on a Saturday or Sunday is not moved to another day.
- Calendar arithmetic uses the proleptic Gregorian calendar. Dates are written `YYYY-MM-DD`.
"""

QUOTE_SCOPE = """# Early repayment quote: scope and validation

The quote operation is `evaluate(request) -> dict`. Apply the rules in order, across this fragment,
`quote_settlement` and `quote_fee`, and stop at the first rule that rejects. A rejection returns
status `REJECTED`, the indicated reason, and `null` for `settlement_date`, `fee_cents` and
`remaining_principal_cents`.

A **full repayment** is one where the requested principal equals the outstanding principal. Any other
accepted request is a **partial repayment**. Business days and public holidays are defined in
`calendar`.

1. **Loan status.** `ACTIVE` passes. `SUSPENDED` returns `LOAN_SUSPENDED`. Any other value returns
   `LOAN_NOT_ACTIVE`.
2. **Amount.** `requested_principal_cents` must be a JSON integer, so it decodes to a Python `int`.
   `true`, `false` and numbers written with a fraction or an exponent, such as `1000.0`, are not
   integers. It must be greater than zero and no greater than `outstanding_principal_cents`.
   Otherwise return `INVALID_AMOUNT`.
3. **Dates.** `request_date`, `requested_settlement_date` and `fixed_rate_end_date` must each be a
   string of exactly four ASCII digits, a hyphen, two ASCII digits, a hyphen and two ASCII digits,
   and must name a real calendar date. Otherwise return `INVALID_DATE`.
4. **Minimum remaining balance.** The remaining principal is `outstanding_principal_cents` minus
   `requested_principal_cents`. If it is greater than zero and less than 500000, return
   `REMAINING_BELOW_MINIMUM`.

Rules 5 and 6 are in `quote_settlement`; rules 7 and 8 in `quote_fee`.
"""

QUOTE_SETTLEMENT = """# Early repayment quote: settlement date and notice

Continues `quote_scope`.

5. **Settlement date adjustment.** If the requested settlement date is a business day, it is the
   settlement date. Otherwise the settlement date is the next business day after it, unless that day
   is in a different calendar month. In that case the settlement date is the last business day
   before the requested settlement date.
6. **Notice.** Count the business days that are after the request date and on or before the
   adjusted settlement date. A partial repayment needs at least 10. A full repayment needs at
   least 20. Otherwise return `NOTICE_TOO_SHORT`.
"""

QUOTE_FEE = """# Early repayment quote: fee and result

Continues `quote_settlement`.

7. **Fee.** If the adjusted settlement date is on or after `fixed_rate_end_date`, the fee is 0.
   Otherwise:
   - The fee-free allowance of a partial repayment is 10% of `original_principal_cents`, rounded
     down to whole cents, minus `prepaid_this_year_cents`, and never less than 0. A full repayment
     has no allowance.
   - The chargeable amount is the requested principal minus the allowance, and never less than 0.
   - The rate is 1% if `fixed_rate_end_date` is at most 365 calendar days after the adjusted
     settlement date, and 2% if it is more.
   - The fee is the chargeable amount times the rate, rounded to whole cents with ties to the even
     cent, and at most 200000.
8. **Result.** Return status `SCHEDULED`, a `null` reason, the adjusted settlement date in
   `YYYY-MM-DD` form, the fee in cents and the remaining principal in cents.
"""

ERRATA = """# Errata register

An erratum replaces the text it names, everywhere that text is used. Where a fragment and this
register disagree, this register wins. Entries are listed oldest first.

| Id | Replaces | New text | Applies to |
|----|----------|----------|------------|
| E-1 | `statements`: "retained for 6 years" | "retained for 7 years" | statements |
| E-2 | `quote_fee`, rule 7: "at most 200000" | "at most 250000" | early repayment quotes |
| E-3 | `arrears`: "after 2 missed payments" | "after 3 missed payments" | arrears |
| E-4 | `calendar`: the list of public holidays | add the first Monday of August, in every year | every operation that counts business days |
| E-5 | `escrow`: "shortfall above 5000" | "shortfall above 7500" | escrow |
"""

CONTRACT = """# Contract: early repayment quote

```yaml
openapi: 3.1.0
info:
  title: Synthetic mortgage servicing
  version: 2.0.0
paths:
  /early-repayments/quote:
    post:
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [loan_status, requested_principal_cents, outstanding_principal_cents,
                         original_principal_cents, prepaid_this_year_cents, request_date,
                         requested_settlement_date, fixed_rate_end_date]
              properties:
                loan_status: {type: string}
                requested_principal_cents: {description: Validated by rule 2, which takes precedence over this schema.}
                outstanding_principal_cents: {type: integer, minimum: 0}
                original_principal_cents: {type: integer, minimum: 0}
                prepaid_this_year_cents: {type: integer, minimum: 0}
                request_date: {description: Validated by rule 3.}
                requested_settlement_date: {description: Validated by rule 3.}
                fixed_rate_end_date: {description: Validated by rule 3.}
      responses:
        '200':
          content:
            application/json:
              schema:
                type: object
                additionalProperties: false
                required: [status, reason, settlement_date, fee_cents, remaining_principal_cents]
                properties:
                  status: {enum: [REJECTED, SCHEDULED]}
                  reason: {enum: [LOAN_NOT_ACTIVE, LOAN_SUSPENDED, INVALID_AMOUNT, INVALID_DATE,
                                  REMAINING_BELOW_MINIMUM, NOTICE_TOO_SHORT, null]}
                  settlement_date: {type: [string, 'null'], format: date}
                  fee_cents: {type: [integer, 'null'], minimum: 0}
                  remaining_principal_cents: {type: [integer, 'null'], minimum: 0}
```
"""

# Neighbouring operations. Named values the errata touch must appear in their fragments.
DISTRACTORS = (
    ("arrears", "Arrears classification and reminder letters.",
     "A loan enters arrears after 2 missed payments.", ("ARREARS_1", "ARREARS_2", "ARREARS_3")),
    ("statements", "Annual and on-request statements: content and retention.",
     "Statements are retained for 6 years.", ("STATEMENT_ISSUED", "STATEMENT_WITHHELD")),
    ("escrow", "Escrow account analysis for taxes and insurance.",
     "A shortfall above 5000 is spread over 12 payments.", ("ESCROW_OK", "ESCROW_SHORTFALL")),
    ("rate_switch", "Switching from a variable to a fixed rate.",
     "A switch needs 5 business days of notice.", ("SWITCH_ACCEPTED", "SWITCH_REFUSED")),
    ("payment_holiday", "Payment holidays and their effect on the term.",
     "At most 2 payment holidays in any 12 months.", ("HOLIDAY_GRANTED", "HOLIDAY_REFUSED")),
    ("overpayment_regular", "Regular monthly overpayments by standing order.",
     "A regular overpayment is at least 5000 per month.", ("OVERPAY_SET", "OVERPAY_REFUSED")),
    ("porting", "Porting a fixed rate to a new property.",
     "A port completes within 6 months of the sale.", ("PORT_OK", "PORT_EXPIRED")),
    ("further_advance", "Further advances on an existing loan.",
     "A further advance is at least 1000000.", ("ADVANCE_OFFERED", "ADVANCE_DECLINED")),
    ("term_extension", "Extending the remaining term.",
     "The term ends no later than the borrower's 75th birthday.", ("EXTENDED", "NOT_EXTENDED")),
    ("joint_borrower", "Adding or removing a joint borrower.",
     "Every borrower signs the transfer deed.", ("TRANSFER_OK", "TRANSFER_PENDING")),
    ("offset_account", "Linked offset savings accounts.",
     "An offset balance below 100000 earns no offset.", ("OFFSET_ON", "OFFSET_OFF")),
    ("direct_debit", "Direct debit collection and failed collections.",
     "A failed collection is retried once after 4 business days.", ("COLLECTED", "RETRY", "FAILED")),
    ("complaints", "Complaint acknowledgement and final response deadlines.",
     "A complaint is acknowledged within 5 business days.", ("ACKNOWLEDGED", "FINAL_RESPONSE")),
    ("redemption_statement", "Redemption statements for solicitors (not a quote).",
     "A redemption statement is valid for 30 calendar days.", ("ISSUED", "EXPIRED")),
    ("bereavement", "Servicing after the death of a borrower.",
     "Interest continues; fees are waived for 12 months.", ("CASE_OPEN", "CASE_CLOSED")),
    ("insurance_check", "Buildings insurance evidence checks.",
     "Evidence is requested every 12 months.", ("EVIDENCE_OK", "EVIDENCE_MISSING")),
    ("product_transfer", "Moving to a new product at the end of a fixed rate.",
     "An offer is made 120 days before the fixed rate ends.", ("OFFER_MADE", "NO_OFFER")),
    ("lease_check", "Leasehold term checks.",
     "A lease must have at least 70 years left at the end of the term.", ("LEASE_OK", "LEASE_SHORT")),
    ("consent_to_let", "Consent to let the property.",
     "Consent lasts 12 months and carries a fee of 15000.", ("CONSENT_GIVEN", "CONSENT_REFUSED")),
    ("interest_rate_change", "Variable rate changes and borrower notice.",
     "Borrowers get 30 calendar days of notice.", ("NOTICE_SENT", "NOTICE_LATE")),
    ("tax_certificate", "Annual interest certificates.",
     "Certificates cover the tax year ending 5 April.", ("CERTIFICATE_ISSUED",)),
    ("account_closure", "Closing the account after the last repayment.",
     "The deeds are released within 20 business days.", ("CLOSED", "OPEN")),
    ("address_change", "Correspondence address changes.",
     "A change is confirmed in writing within 2 business days.", ("ADDRESS_UPDATED",)),
    ("fees_tariff", "General tariff of servicing fees (not the early repayment fee).",
     "Duplicate statement 1000; arrears letter 2500; deeds copy 3500.", ("TARIFF_APPLIED",)),
    ("data_retention", "Retention of servicing records.",
     "Call recordings are kept for 2 years.", ("RETAINED", "PURGED")),
)

FILLER = (
    "Agents record the outcome code and the date on the servicing log.",
    "A request received after 17:00 is treated as received on the next business day.",
    "Where a borrower asks for a review, the case is passed to a second agent.",
    "The outcome is sent to every borrower named on the loan.",
    "Amounts are held in whole cents; a figure shown to the borrower is formatted for display only.",
    "This operation never changes the contractual monthly payment by itself.",
    "A manual override needs a supervisor's reference in the log.",
    "Vulnerable borrowers are offered a call back before a letter is sent.",
    "This fragment does not apply to early repayment quotes.",
    "Use the calendar fragment for every count of business days.",
)


def _distractor(rng, name, description, rule, codes):
    lines = [f"# {description[:-1]}", "", f"Status: published 2025-{rng.randrange(1, 13):02d}-"
             f"{rng.randrange(1, 29):02d}. This fragment does not apply to early repayment quotes.", ""]
    lines += [f"1. {rule}"]
    picks = rng.sample(FILLER, 6)
    for n, text in enumerate(picks, 2):
        lines.append(f"{n}. {text}")
    lines += ["", "## Outcome codes", ""]
    for code in codes:
        lines.append(f"- `{code}`: recorded by the servicing agent; reference {rng.randrange(1000, 9999)}.")
    lines += ["", "## Worked note", ""]
    for _ in range(rng.randrange(8, 13)):
        amount = rng.randrange(1000, 5_000_000)
        days = rng.randrange(1, 40)
        lines.append(f"- Case {rng.randrange(10000, 99999)}: {amount} cents, {days} days, outcome "
                     f"`{rng.choice(codes)}`. {rng.choice(FILLER)}")
    return "\n".join(lines) + "\n"


def fragments():
    rng = random.Random("agentbench-phase2-w1-fragments-v1")
    core = {
        "calendar": ("Business days and public holidays used by every servicing operation.", CALENDAR),
        "quote_scope": ("Early repayment quote: scope, rule order and rules 1 to 4.", QUOTE_SCOPE),
        "quote_settlement": ("Early repayment quote: rules 5 and 6 (settlement date, notice).", QUOTE_SETTLEMENT),
        "quote_fee": ("Early repayment quote: rules 7 and 8 (fee, result).", QUOTE_FEE),
        "errata": ("Errata register: corrections that replace text in other fragments.", ERRATA),
        "contract": ("OpenAPI contract of the early repayment quote request and response.", CONTRACT),
    }
    extra = {name: (description, _distractor(rng, name, description, rule, codes))
             for name, description, rule, codes in DISTRACTORS}
    names = sorted(core) + sorted(extra)
    rng.shuffle(names)  # no position gives the relevant fragments away
    every = core | extra
    return {name: every[name] for name in names}
