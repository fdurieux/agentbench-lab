# Amendment 02 to the execution-pattern pre-registration

*2026-12-21. **Post-data:** phase 1 ran on 2026-12-21 between 09:24 and 09:36 UTC under amendment 01, and its results exist. This amendment changes no hypothesis, arm, bar or void condition. It closes two gaps in how phase 1 was executed. Neither gap was chosen after seeing a result: both are defects in the execution script and in the cost accounting, and they apply equally to every arm.*

## 1. Gap 1: arm R was not scored (H4)

Section 6 of the pre-registration requires the reference implementation (`research/deterministic-workload-generation/oracle.py`) to pass all 96 holdout cases. If it does not, the run stops and the workload is examined. `run_phase1.py` under amendment 01 did not score R.

- **For the phase 1 run that exists:** score R on the same private workload with [`score_reference.py`](../../research/execution-pattern-phase1/score_reference.py), using the runner's own sandbox scorer and no model call. If R fails any holdout case, phase 1's results are reported as resting on a faulty workload, and no hypothesis is reported as holding.
- **For any later run:** `run_phase1.py` now scores R before the live check and stops (exit 4) if H4 fails, before any paid call.

## 2. Gap 2: cost was incomplete

The endpoint reported input and output tokens for every call but no cached-token count. The runner then priced all input at the cache-read rate and marked every cost as incomplete. Section 5 of the pre-registration ranks arms on cost only where usage is complete.

- **For the phase 1 run that exists:** recompute each arm's cost from the tokens the runner recorded per attempt, with every input token at the full input rate (USD 2 per million) and output at USD 10 per million. [`recompute_costs.py`](../../research/execution-pattern-phase1/recompute_costs.py) does this. The result is an upper bound. An arm counts as complete when every call reported usage. Cost per accepted task is then ranked under section 5 on these figures, and the report says the ranking rests on this post-data accounting.
- **For any later run:** `run_phase1.py` prices cached input at the full input rate (`cached_input_per_million: 2.0`). A missing cached count then gives a complete upper bound, and the spend guard counts that upper bound as spent.

## 3. What does not change

The phase 1 acceptance counts, the hypotheses and their bars, and the void conditions stay as they are. No paid call is authorised by this amendment.
