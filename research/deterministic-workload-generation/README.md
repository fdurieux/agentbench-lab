# AgentBench Lab — offline workload generator (prototype)
Python 3.11+, standard library only. No network or model calls. Run from this directory:

```sh
python generate.py --seed agentbench-v1 --out generated
python -m unittest -v
python coverage_report.py
```

`generated/cases.json` preserves the six original case fields, input keys, response keys, group vocabulary and split labels. Copy the original workload directory locally, replace only its cases.json with the generated file, and use the repository's `--workload` option. Keep the manifest outside the candidate-visible environment. Do not copy the oracle or holdout answers into prompts. The full Cartesian suite is a stress suite, not a recommended default repair-loop workload: 2,736 visible cases may materially increase repair latency. Retain the original 13 as a separately reported regression suite (`baseline-cases.json`). The original offline experiment did not modify the repository; this research branch archives it separately from the production workload. No upstream runner execution was performed; integration instructions are based on its README and policy.

## Design
- 12 anchor dates in six calendar families, two per family; 3 statuses × 8 amount boundaries × 19 date scenarios per anchor. Full cross-product, including masked failures. Amounts are integer cents; outstanding balance is nonnegative. Cases stay within the OpenAPI request shape. Date strings may be invalid by design.
- SHA-256 canonical input IDs, deterministic ordering, seed-controlled anchor allocation, equal visible/holdout counts. Every anchor stays wholly within one split. A new seed changes assignment, not underlying input population; it is not a new independent dataset. Public seeds/code cannot ensure secrecy. Freeze a private evaluation manifest and keep answers inaccessible to the agent. The original cases are not appended to avoid mixing their historical split with the new assignment.
- Two independent implementations: ordered datetime policy and separate Gregorian integer arithmetic / failure-priority table. Every generated expected outcome must match both; original literal fixtures cross-check both. Independence is algorithmic, not independent human authorship. Shared policy interpretation and strict date-format assumption remain possible common-mode errors.
- Difficulty annotations: hard = multiple failed rule categories; medium = boundary, weekend, malformed date or special calendar family; easy = other single/simple cases. Calendar family is a domain-stratum proxy, not a demonstrated knowledge gradient. These labels describe structural complexity, not measured LLM difficulty. Report per stratum as well as overall, because the Cartesian suite is deliberately rejection-heavy and imbalanced.
- Critical flag: date/notice rejection or multiple failures. This is a proposed stricter marking convention, not a normative upstream decision; confirm before using critical-failure thresholds. Existing group labels are reused; the winning rule determines rejection group.

## Files
`generate.py`, `oracle.py`, `independent.py`, `mutants.py`, `test_workload.py`, `coverage_report.py`, `baseline.py`, `baseline-cases.json`, `generated/`, `coverage.json`, `test-results.txt`, `FIT-GAP.md`.

## Archival reproducibility
The default seed is `agentbench-v1`. The original ZIP's generated JSON files have the following SHA-256 checksums:
- cases.json: `5d21b00897630035f8890ba7b1c9110c8c369e3feb3669109d585228e1415d19`
- manifest.json: `f404eb0227394f6f7613425973e7d4bdde7808a15df9a3c341c4c638ae77dbd0`

The five standalone tests were rerun successfully on the extracted package before archival. Full profiler integration and real-model evaluation remain out of scope.
