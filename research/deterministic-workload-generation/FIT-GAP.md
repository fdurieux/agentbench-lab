# Fit/gap assessment

## Sources and scope
Woodward, Gao, Kvasiuk, Smith, Sala & Münchmeyer, *Fine-tuning small reasoning models for quantum field theory*, Machine Learning: Science and Technology 7 (2026) 055029, published 30 September 2026, DOI https://doi.org/10.1088/2632-2153/aea39e. Read the supplied Drive paper, especially sections 3.1–3.5. Their method targets training, not a neutral benchmark; they explicitly identify generation/filtering model bias. No claim that QFT fine-tuning results transfer to mortgage coding tasks.

Upstream read-only sources: https://github.com/fdurieux/agentbench-lab/blob/main/workload/cases.json (blob db27f0b4f9ad91a3be84d8a503c2b55c8d2ba67d), https://github.com/fdurieux/agentbench-lab/blob/main/workload/policy.md (6a8d42ac4326914fcbe9c7e48c6ac745406c2bb2), https://github.com/fdurieux/agentbench-lab/blob/main/workload/openapi.yaml (65f2e40d9df0ff7de67d78ccd5d4993734af57e8), repository README (ab345564ec0564522929552e8e0b367c652b465a). Original fixtures manually transcribed; outcomes checked against both oracles.

| Paper finding | Transfer | Remaining gap |
|---|---|---|
| Explicit executable answer contracts and multiple verification points (§3.1) | Exact JSON outcomes across boundary sweep, independent reference implementations | Does not prove arbitrary candidate correctness; shared interpretation risk |
| Separate operational and domain difficulty (§3, 3.3) | Rule interaction labels plus calendar strata | Single policy domain; no real domain difficulty ladder or empirical calibration |
| Structured problem seeds, coverage and repetition avoidance (§3.3–3.4) | Enumerated anchor/status/amount/date grid, content hashes, grouped split | Near-equivalent scenarios remain; no novel policy families |
| Quality control and independent verification (§3.4) | Dual algorithm agreement, literal baseline, mutation tests | No independent human review; no frontier consensus (intentionally) |
| Human-adapted vs synthetic evaluation (§3.3–3.5) | Keep original regression fixtures distinct | Existing fixtures synthetic too; no independent human-authored external evaluation |
| Model-selection bias warning (§3.4) | No LLM-generated or LLM-filtered cases | Designer-selected mutants and boundaries still bias evaluation |

## Evaluation and risks
See coverage.json for exact per-mutant failure counts and test-results.txt for test execution. Mutation detection means at least one mismatching response (or candidate exception). These are handpicked source mutations, not exhaustive mutation analysis. The initial holdout missed weekend-before-notice; changing the second ordinary anchor to a Monday fixed this on the tested seed. No paid calls, no Git writes during the original offline experiment. Runner sandbox and full profiler integration were not exercised. A guessed task filename and scorer filenames were not accessible; use the original workload directory rather than constructing missing upstream files.

High priority: add a compact stratified visible suite and report separate full holdout results; verify the scorer integration using stub mode on a sandbox-capable host. Freeze suite version and criticality policy before comparing configurations. Report acceptance, per-difficulty and per-group error rates, critical failures and repair overhead separately; changing workload invalidates direct comparison with historical timings. Full Cartesian case counts overweight correlated and masked failures; do not treat each as statistically independent. All-pass acceptance is sensitive to suite size. For empirical discrimination, compare candidate pass rates on frozen strata and multiple separately authored policies, then estimate uncertainty across tasks/attempts, not raw correlated cases. Keep test inputs/answers outside agent access except intentional visible feedback. Public code enables reconstructing the split; a private future anchor pool is necessary for genuine holdout secrecy. Seed rotation alone is insufficient.

Out of scope: request schema violations (wrong types, extra keys, unknown statuses), dates near year 9999 where rolling may overflow, additional mortgage rules, model accuracy/difficulty claims, RL/SFT. Resolve these through explicit contract extension before including them. The generator is a deterministic stress-suite prototype, not a general benchmark generator for arbitrary tasks.

## Measured result
5472 generated cases; {'holdout': 2736, 'visible': 2736}. Mutation detection: {'baseline': 17, 'visible': 22, 'holdout': 23} out of 23. Difficulty counts: {'visible': {'hard': 1632, 'medium': 1083, 'easy': 21}, 'holdout': {'medium': 1083, 'hard': 1632, 'easy': 21}}.
