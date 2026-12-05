# AgentBench Lab — implementation backlog

**Version:** 0.1 · **Date:** 2026-12-05 · **Status:** proposed for review

## Purpose and baseline

Evolve AgentBench Lab from a small regression benchmark into a reproducible, governed environment for comparing coding agents, model endpoints, workflows and serving deployments. Preserve the existing default 13-case workload and the independently merged research baseline; new workload modes remain opt-in until explicitly accepted.

- [PR #1 — deterministic research baseline](https://github.com/fdurieux/agentbench-lab/pull/1): merged; 5,472 cases, dual oracles and reported 23/23 known mutant detection in the public holdout.
- [PR #2 — compact/private holdout tooling](https://github.com/fdurieux/agentbench-lab/pull/2): merged; 144 cases (48 visible / 96 holdout), private anchor selection and stratified reporting. Merge does **not** establish sandbox validation or empirical model accuracy.
- [PR #3 — illustrated documentation](https://github.com/fdurieux/agentbench-lab/pull/3): merged; see [architecture](docs/architecture/workload-evaluation-architecture.md), [research summary](docs/research/deterministic-workload-generation.md) and [fit/gap](research/deterministic-workload-generation/FIT-GAP.md).
- Baseline main commit at backlog creation: `c8ea596d3c31d8057929d683b7c7dc28d65f7a4e`.
- Outstanding: real sandbox and loader gates, CI/rulesets, criticality review, empirical calibration, stress batching and independent policy domains. No CI workflow is present in the inspected tree. The original default workload remains unchanged.

## Operating contract

This file is the canonical implementation backlog. GitHub issues/milestones are optional execution views, not a second source of truth. Task IDs are stable; do not recycle them. One task or a small coherent set per PR; record task IDs in PR descriptions and link evidence here. Status vocabulary: **TODO**, **IN PROGRESS**, **BLOCKED**, **DONE**. Check a box only when all acceptance criteria have evidence; a merged PR alone is not proof of acceptance. Use squash merges; no auto-merge for implementation changes until required CI and main protection are verified. Preserve research provenance, avoid silent changes to normative policy, record suite and runner versions. No paid model calls, no production secrets, no private keys or private holdout data in Git; local/free model evaluation requires an explicitly approved environment. Do not weaken isolation to pass tests. Owner decisions remain with the repository maintainer; role assignments below are proposed, not personal commitments.

## Milestone map

| Milestone | Outcome | Depends on | Priority | Status |
| --- | --- | --- | --- | --- |
| M1 | Repository governance and reliable CI gates | — | P0 | TODO |
| M2 | Validated, frozen compact capability benchmark | M1 | P0 | TODO |
| M3 | Empirical model and difficulty calibration | M2 + approved endpoint | P1 | TODO |
| M4 | Bounded and isolated stress-suite execution | M2 | P1 | TODO |
| M5 | Multi-domain verifiable benchmark | M2; coordinate with M3/M4 | P2 | TODO |
| M6 | Durable research and knowledge governance | Starts with M1; ongoing | P1 | TODO |

Critical path: M1 → M2 → M3. M4 and M5 can proceed independently after M2 acceptance when scope/resources permit. M6 is cross-cutting, not a reason to postpone documentation until the end. P0 = immediate acceptance blocker; P1 = next major capability; P2 = expansion. No dates or effort estimates are implied.

## M1 — CI quality gates and repository governance

**Goal:** establish fail-closed automated checks before expanding implementation. **Owner role:** maintainer + CI contributor.

- [ ] **M1.1 — Agent and contribution contract** (P0; TODO; no dependency). Add root AGENTS.md and CONTRIBUTING.md covering offline constraints, scoped changes, task IDs, tests/evidence, protected baseline, private data, branch and merge policy. AC: instructions identify authority (policy/OpenAPI), required gates and prohibited shortcuts; examples distinguish fixture from real-model evaluation; maintainer reviews.
- [ ] **M1.2 — Standard-library CI and immutable research check** (P0; TODO; M1.1). Add .github/workflows/ci.yml triggered on PR and main pushes; pinned trusted action revisions, least-privilege read permissions, no secrets or paid endpoints. Run original research tests from their directory and compact unit/loader tests on supported Python, including 3.11. AC: baseline oracle agreement and reproducible case/manifest hashes, schema/quotas/split separation, known public mutation thresholds (22 visible, 23 holdout), private test-key reproducibility, calibration hash mismatch rejection; no unexpected skip or swallowed failure. A deliberately broken check must fail CI. Publish sanitized logs; no private outputs.
- [ ] **M1.3 — Real sandbox CI gate** (P0; TODO; M1.2). Provision disposable Linux with Bubblewrap, prlimit, libseccomp and working namespaces; run profiler and compact integration tests, including local HTTP stub and sandbox verification. AC: reference fixture accepted, weak notice fixture rejected, ranking and trace/report assertions pass, timeout and isolation checks pass; no sandbox bypass or skip counts as success. If hosted runner cannot support namespaces, record blocker and use a trusted isolated ephemeral runner (not an exposed persistent self-hosted runner executing untrusted PR code). Record platform/tool versions and sanitized run link.
- [ ] **M1.4 — Main protection, merge settings and branch hygiene** (P0; TODO; M1.2–M1.3). Maintainer configures required PRs and stable named CI checks, blocks force-push/deletion and direct bypass as feasible, retains squash and repository auto-merge, enables automatic head deletion, removes obsolete merged heads after verifying content. AC: ruleset/settings evidence, failing PR blocked, passing PR eligible; no unreviewed PR-level auto-merge. Do not require checks before they exist; if permissions prevent configuration, record BLOCKED and maintainer action.
- [ ] **M1.5 — Acceptance evidence** (P0; TODO; M1.1–M1.4). Record CI run IDs, exact commits and owner approval; update backlog. AC: all M1 gates pass on main and protection demonstrably enforced; no paid calls, no private material. M1 acceptance is explicit.

## M2 — Compact benchmark validation and freeze

**Goal:** make the merged opt-in capability suite a validated and versioned experimental instrument without replacing regression. **Owner role:** benchmark contributor + policy reviewer.

- [ ] **M2.1 — Reproduce merged implementation** (P0; TODO; M1). Run `python -m unittest discover -s tests -p test_compact.py -v` and `python -m unittest discover -s tests -p test_compact_integration.py -v`; run fixture profiler against generated public suite using the existing --workload flag. AC: 144 unique cases, 48/96 split, exact quotas 12/18/18 and 12/42/42, reference accepted, weak rejected, valid reports; output within 64 KiB; check baseline 13-case hash remains unchanged. Record actual results, not prior claims.
- [ ] **M2.2 — Audit coverage and difficulty labels** (P0; TODO; M2.1). Report outcome and rule-reason distributions, boundary/precedence and calendar-family coverage by split. Review masked failures and the reported six baseline mutant gaps; add independently authored sentinel cases/mutants if useful in separate version. AC: public coverage reproduces 22/23 visible and 23/23 holdout; scheduled floors met; distinguish selected-mutant detection from unbiased model discrimination. Document structural labels and single-domain limits.
- [ ] **M2.3 — Private holdout assurance** (P0; TODO; M2.1). Verify local secret management, disjoint IDs/anchors from public cases, reproducibility, permissions and no leakage of holdout answers into agent prompts or traces. Test only disposable keys in CI; measure robustness against independently selected mutations without selecting private cases to kill known mutants. AC: private outputs external and access-restricted, no keys/answers in logs or Git, report private coverage separately; limitations of finite input space documented.
- [ ] **M2.4 — Criticality and acceptance decision** (P0; TODO; M2.2). Review existing proposed critical flags with policy owner, including masked failures and timeout/build error handling. AC: versioned ADR defines criticality, all-pass versus partial accuracy and failure treatment; no implicit changes to existing thresholds; maintainer approves.
- [ ] **M2.5 — Freeze capability v1** (P0; TODO; M2.1–M2.4). Freeze generator/version, policy/OpenAPI, case/manifest hashes, selector settings, criticality and reference execution environment. AC: public freeze manifest and reproducible instructions; private manifest/key retained locally only; historical comparisons labeled with suite version; update stale draft-status descriptions in architecture with actual merged/validated state. Explicit accept/reject decision on default adoption; regression retained.

## M3 — Empirical difficulty calibration and model comparison

**Goal:** measure actual capabilities rather than infer difficulty from structural labels. **Owner role:** experiment lead + maintainer.

- [ ] **M3.1 — Preregister protocol and approval** (P1; TODO; M2). Select approved local/free models, hardware/runtime, revisions, prompts, token/repair budgets, repeats, fixed splits and uncertainty method; no paid calls. AC: owner approves protocol and environment; comparable matched runs, predefined metrics/stop criteria, private data boundaries and documented limitations; fixture results excluded from real-model evidence.
- [ ] **M3.2 — Execute controlled pilot** (P1; TODO; M3.1). Use frozen workload and configurations, compare model/workflow/serving variants one controlled factor at a time; collect independent attempts and trace evidence. AC: pinned manifests and observed results, including failure statuses, attempt accuracy, acceptance, latency, cost assumptions and repair overhead; aborted/failed runs retained; no private material published.
- [ ] **M3.3 — Difficulty and ranking analysis** (P1; TODO; M3.2). Validate strata with hash-bound reporting; compare easy/medium/hard and public/private outcome rates, rank stability across repeat runs. AC: uncertainty across independent attempts/tasks (not treating correlated cases as independent); identify saturation, inversions and sensitivity to weights; no broad model claims from one policy.
- [ ] **M3.4 — Calibration decision and release record** (P1; TODO; M3.3). Propose revised structural/empirical labels or selection weights only if supported. AC: separate calibration version, rationale/evidence, no test-set tuning presented as independent validation; maintainer accepts next comparison protocol. Reserve unseen evaluation data.

## M4 — Scalable stress-suite execution

**Goal:** evaluate 5,472 cases without exceeding the current single-probe 64 KiB cap or changing scoring semantics silently. **Owner role:** profiler/sandbox contributor.

- [ ] **M4.1 — Batch semantics ADR** (P1; TODO; M2). Decide batch size/output bound, per-batch vs total timeout, execution isolation, candidate state/reset semantics, ordering, partial failures, critical failures and reporting. AC: explicit threat model, design alternatives and approved invariants; no reusing trusted state in untrusted candidate environment.
- [ ] **M4.2 — Implement opt-in bounded scoring** (P1; TODO; M4.1). Add deterministic batches with bounded bytes/resources, aggregate case results and statuses without dropping IDs. AC: exact JSON comparison and fail-closed behavior; unchanged default small-suite semantics; distinct scoring overhead; no secret answers exposed; batch sizing validated and capped.
- [ ] **M4.3 — Stress and adversarial regression tests** (P1; TODO; M4.2). Exercise reference, known weak fixture, malformed/oversized outputs, exceptions/timeouts, order and state-dependent candidates. AC: reference all-pass over all 5,472 cases, weak fails, no silent partial pass, no duplicate/missing case IDs, limits enforced; compare batched/single results for stateless candidates within budget; original and compact regressions pass.
- [ ] **M4.4 — Measure and release stress mode** (P1; TODO; M4.3). Document batch overhead, latency attribution and safe usage; record versioned results/config. AC: complete stress evidence on capable host, limits and non-equivalence for stateful candidates stated; no default adoption without approval.

## M5 — Multi-domain verifiable workloads

**Goal:** extend beyond mortgage servicing without conflating domain breadth with operational difficulty. **Owner role:** domain spec authors + benchmark contributor.

- [ ] **M5.1 — Domain-independent workload contract** (P2; TODO; M2). Specify task brief, policy/API/schema, fixture interface, versioned manifest, domain/operational dimensions, quality gates and source provenance. AC: existing workload supported unchanged; domain adapters have explicit contracts and failure semantics; review against loader/scorer constraints.
- [ ] **M5.2 — Independently authored pilot policies** (P2; TODO; M5.1). Select at least two additional synthetic policy/task families with different reasoning structures (e.g. entitlement eligibility and constrained scheduling; final choices approved by owner). AC: unambiguous contracts, literal human-reviewed fixtures, no real customer data, separate reference algorithms, scoped negative/edge cases and policy precedence.
- [ ] **M5.3 — Generation and cross-domain validation** (P2; TODO; M5.2). Produce deterministic generators and reproducible public/private splits for each family; tests for disjointness, agreement, mutation coverage and sandbox feasibility. AC: per-domain quality evidence, no reuse of calibration holdout as final test, complete schema/version traceability; use M4 batching only if necessary and accepted.
- [ ] **M5.4 — Generalization experiment** (P2; TODO; M5.3 + M3 protocol; M4 if required). Run approved local/free matched comparisons over independent policies; report domain and operational difficulty separately. AC: per-domain and aggregate metrics with uncertainty and documented weighting, no unsupported generalization claims; release decision recorded.

## M6 — Research and knowledge governance (cross-cutting)

**Goal:** preserve rationale, reproducibility and traceability independently of implementation. **Owner role:** maintainer + all contributors.

- [ ] **M6.1 — ADR and evidence convention** (P1; TODO; M1.1). Establish docs/architecture/decisions/ and ADR index/template with status, context, alternatives, constraints, consequences, provenance and acceptance. AC: link existing illustrated architecture and research without rewriting frozen artifacts; distinguish historical snapshot from current status.
- [ ] **M6.2 — Research intake and traceability** (P1; TODO; M6.1). Document paper/source → hypothesis → offline prototype → fit/gap → acceptance → implementation task; retain original artifact checksums and explicit transfer limits. AC: example trace from Woodward paper through PR #1/#2 and backlog IDs; private data and unverified claims excluded from public reports.
- [ ] **M6.3 — Experiment registry and versioning** (P1; TODO; M6.1 + M2.5). Define versioned public metadata schema for workload, runner, configuration and model/runtime IDs; link sanitized evidence, keep private hashes/manifests/results according to exposure policy. AC: records distinguish fixture/real execution, evidence state and limitations; reproducible references without committing secrets or private cases.
- [ ] **M6.4 — Recurring backlog reconciliation** (P1; TODO; M6.1; ongoing). At each milestone/PR review, reconcile task state, evidence, dependencies, blockers and next action; keep diagrams in sync with accepted architecture. AC: no checked task without evidence; explicit maintainer acceptance and dated change log; no autonomous paid work or background execution assumed.

## Next action

Start **M1.1**, then M1.2/M1.3; do not declare M1 accepted until M1.4 and M1.5 evidence exists. M2 is the next functional acceptance gate. The original research remains a separate historical baseline; changes to its artifacts require an explicit new version, not a silent rewrite.

## Evidence and change log

| Date | Entry | Evidence |
| --- | --- | --- |
| 2026-12-05 | Initial six-milestone roadmap, 26 tasks; all implementation tasks open | PRs #1–#3 and inspected main commit listed above; no new tests executed for backlog creation |
