# Amendment 04 to the execution-pattern pre-registration: authorisation for phase 1b

*2026-12-21. Pre-data for phase 1b: no phase 1b call has been made and no phase 1b result exists. This amendment changes no hypothesis, arm, setting, bar, stop rule or void condition of [amendment 03](execution-pattern-preregistration-amendment-03.md). It only authorises the run and sets the spend cap.*

## 1. Authorisation

The repository owner's written authorisation, given on 2026-12-21 at 14:48 UTC:

> "Run the agentbench on sonnet 5.5 with the $10 cap"

An earlier go-ahead at 12:33 UTC was withdrawn by the owner a minute later ("Stop"), before any call. Nothing was run under it.

No other paid call is authorised by this amendment.

## 2. What it sets

- Model: `claude-sonnet-5-5`, through the same endpoint and with the same parameters as amendment 01, priced as amendment 02.
- `CAP_USD = 10.0` in `research/execution-pattern-phase1b/run_phase1b.py`. The guard stops the run (exit 3) before any invocation whose worst case would take spend past the cap. A stopped run is void.
- The evaluation workload is generated in private mode with a new key, `key-phase1b`, kept outside the repository, as amendment 03 requires.
