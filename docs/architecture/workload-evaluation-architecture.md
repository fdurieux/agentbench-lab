# Workload evaluation architecture

**Decision record and illustrated conversation digest — 2026-12-05.** This is a technical synthesis of the conversation, not a verbatim transcript or an approval of the draft implementation.

## Status and provenance

- [Research PR #1](https://github.com/fdurieux/agentbench-lab/pull/1) merged as standalone baseline [400e1b6](https://github.com/fdurieux/agentbench-lab/commit/400e1b63ce62027c668c37e943b04f0472092d8a).
- [Implementation PR #2](https://github.com/fdurieux/agentbench-lab/pull/2) is draft at [480070b](https://github.com/fdurieux/agentbench-lab/commit/480070bb334f86393db6006475319069e7201884). Its compact tooling is not on main at the time of this record.
- [Illustrated research summary](../research/deterministic-workload-generation.md) records the source paper, findings and evidence boundaries. Original artifacts remain in [research/deterministic-workload-generation](../../research/deterministic-workload-generation/README.md).

## System architecture

![Deterministic workload generator](../research/diagrams/generator-architecture.svg)

The policy and OpenAPI contract govern the cases. A deterministic grid enumerates cases; separate algorithms must agree on exact expected JSON. The generator aborts on disagreement. Stable hashes identify inputs; metadata is kept in a sidecar, leaving the six-field case schema intact. Anchor-level split allocation prevents exact anchor reuse between public generated splits, but a public seed and generator are not a secret.

## Three complementary evaluation tiers

![Three-tier benchmark architecture](../research/diagrams/three-tier-benchmark.svg)

| Tier | Purpose | Status |
| --- | --- | --- |
| Regression | 13 cases; fast feedback and historical comparisons | Existing default |
| Capability | 144 cases; controlled comparison and difficulty reporting | Opt-in tooling in draft PR #2 |
| Stress | 5,472 cases; rule combinations and mutation analysis | Merged research asset; not a single-batch scorer workload |

The tiers need not be run sequentially. Do not compare latency or all-pass rates across different workload sizes without explicitly controlling for changed workloads. The current scorer uses a single probe and a 64 KiB output cap; the compact reference output was reported as about 11 KiB. Full stress execution requires a future bounded batching design, with state-reset, timeout, failure and acceptance semantics decided explicitly.

## Private evaluation boundary (proposed)

![Private holdout architecture](../research/diagrams/private-holdout-architecture.svg)

Public development cases can be optimized against known mutants. For a separate evaluation, PR #2 proposes a fixed public 48-case visible set and a 96-case holdout selected using a local random key (at least 32 bytes) and HMAC-based calendar anchors excluded from the public pool. Keep the key, entire private workload, metadata, answers, results and backups outside the repository and agent-accessible paths. The scorer compares responses in the parent process; do not send holdout answers into prompts. No actual private key or workload has been committed. Keyed selection does not make the finite structured input space cryptographically secret; a separate private policy family would provide stronger evidence of generalization.

## Decisions and alternatives

| Decision | Rationale | Alternative / limitation |
| --- | --- | --- |
| Separate research, implementation and documentation PRs | Preserve a stable evidence baseline | No implicit adoption of the new suite |
| Preserve existing case contract | Reuse current loader/scorer | Difficulty and provenance live in sidecar |
| Deterministic generation and dual oracles | Reproducible, offline, no paid generation | Common policy interpretation can still be wrong |
| Opt-in compact selection | Avoid 64 KiB cap and repair-loop overhead | Full suite retained; compact loses exhaustive combinations |
| Public development vs private holdout | Reduce straightforward reconstruction | Public optimized suite is not unbiased; private coverage unverified |
| Structural difficulty, separate calibration | Avoid equating rule counts with model capability | Empirical calibration needs real independent attempts |
| Keep criticality proposed | No change to existing thresholds or default workload | Review which failures are critical before adoption |

## Acceptance and roadmap

Before PR #2 is ready, run its workload-loader and real fixture integration tests on a sandbox-capable Linux host with Bubblewrap, prlimit, libseccomp and unprivileged user namespaces. Prior standalone evidence was four passes and one skip; full sandbox integration was not run. Review difficulty quotas, scheduled outcome floors, criticality convention, private handling and the public mutation-optimized development selection. Do not disable sandbox checks to bypass the gate.

Then freeze a capability version and the exact suite/config/model hashes; compare multiple independent attempts on approved local/free endpoints only unless explicitly authorized otherwise. Inspect accuracy by split and structural difficulty, acceptance, cost, latency and repair overhead. Treat correlated cases as correlated, not independent samples; compare across independently authored policies. No empirical model calibration has yet occurred.

Longer term: bounded stress batching, wider independently authored policy families, stronger contamination controls, and review of whether compact becomes a default. Keep the original regression benchmark and research baseline available.

## Editable diagrams

All SVGs are text-based version-controlled assets with accessible titles and descriptions; editable Mermaid sources accompany the three architecture diagrams in [diagrams](../research/diagrams/). The charts are directly editable SVGs. They reconstruct the substantive chat visuals, not pixel-exact UI screenshots.
