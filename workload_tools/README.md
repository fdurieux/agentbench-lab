# Compact workload v1 (opt-in)

Implementation follow-up to research baseline 400e1b63ce62027c668c37e943b04f0472092d8a. No changes to the archived research, existing 13-case default workload, runner, scorer or default thresholds. The compact workload uses the existing --workload option.

## Public development suite

From the repository root (Python 3.11+):

```sh
python -m workload_tools.compact --out out/compact-public
python -m unittest discover -s tests -p test_compact.py -v
python -m unittest discover -s tests -p test_compact_integration.py -v
python -m profiler run --config examples/demo.json --workload out/compact-public --out out/compact-demo
python -m workload_tools.calibrate --workload out/compact-public --results out/compact-demo/results.json
```

The integration test requires Linux with Bubblewrap, prlimit, libseccomp and working unprivileged user namespaces. It uses only fixture models and zero pricing. Do not disable sandbox checks to get a passing test.

144 cases: visible 48 (12 easy, 18 medium, 18 hard); holdout 96 (12 easy, 42 medium, 42 hard). Select by deterministic greedy public mutation coverage, minimum scheduled outcomes (12/24), new boundary and pairwise features, then hash tie-break. Public split stays identical to the frozen research split. All 22 public visible and 23 public holdout mutant witnesses are retained; this is development-set optimization, not unbiased evidence of LLM discrimination. Public outcome counts: visible 13 scheduled/35 rejected; holdout 24 scheduled/72 rejected. All six calendar families represented in both splits. Full coverage of all combinations is not claimed. Structural labels and criticality are inherited from research, not calibrated or approved normative rules. Acceptance remains all-pass.

The existing sandbox has a 64 KiB output cap; reference JSON for 144 cases is roughly 11 KiB. The full 5,472-case suite exceeds the single-probe budget. It remains a separate stress asset, not a compatible replacement for the existing default. Future stress integration requires bounded batching and a decision about state and timeout semantics.

## Private evaluation

Create and store a new random key locally, outside the repository. Never reuse the public test keys. Linux/macOS shell:

```sh
umask 077
mkdir -p "$HOME/.agentbench-private"
python -c 'import secrets, pathlib; p=pathlib.Path.home()/".agentbench-private"/"key"; p.open("xb").write(secrets.token_bytes(32))'
python -m workload_tools.compact --private-key "$HOME/.agentbench-private/key" --out "$HOME/.agentbench-private/workload-v1"
```

Private mode keeps the same 48 visible cases but uses 96 holdout cases from separate HMAC-selected calendar anchors; the public suite is not used to select private mutant witnesses. Both oracles verify the candidate cases. No key is serialized. CLI rejects key paths and private output paths inside the repository. Generated directory is created with mode 0700. Keep the key, entire workload (including manifest), results, and backups outside the repository and outside agent-accessible locations. Do not upload private output to GitHub or external model prompts. Run the fixture smoke test on public data before evaluating private data. If a candidate sees any private cases, invalidate that evaluation pool. Keyed selection prevents straightforward reconstruction of the exact selected cases, but the small structured calendar search space and public policy are not cryptographically secret; independent private policies and wider input variation are needed for stronger generalization. Private mutation detection has NOT been established by the public gate.

## Calibration protocol

The calibrate command reads existing results and exact workload hashes, joins sidecar difficulty labels to case IDs, and reports mean/min/max per-attempt accuracy by split and difficulty. Missing checks count as failed; foreign IDs and mismatched case hashes are rejected. Keep the raw results private if using a private pool. The report is descriptive, not a confidence interval; correlated cases are not independent samples. Manifest metadata is trusted locally; do not edit it after freezing a suite. Save an external checksum of the manifest and all spec files with each experiment.

Next gate: run the fixture integration on a sandbox-capable host, then use an explicitly approved free/local endpoint and freeze model revisions, prompts, configuration, workload and time/cost conditions. Compare multiple independent attempts on the same suite, inspect difficulty ordering and failure distribution, and validate on independent task policies. No real model accuracy or difficulty calibration has been measured, no paid calls made. Do not infer model ranking from fixture results.

## Evidence at this revision

Standalone execution of test_compact.py: 4 passed, 1 skipped (actual profiler package unavailable in isolated local test copy); the compact public suite retained 22/23 visible and 23/23 holdout mutants. Private tests used only disposable, public test keys. Full profiler/sandbox integration has not run: Bubblewrap unavailable in the execution environment. The integration gate is supplied and must pass before this branch is marked ready for merge. No private evaluation key or generated private workload is committed.
