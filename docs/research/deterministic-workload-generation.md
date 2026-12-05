# Deterministic workload generation — illustrated research digest

## Research question and source

Can AgentBench Lab's 3 visible + 10 holdout fixtures be extended with reproducible, independently verified difficulty variation and boundary combinations, without paid model calls or initially changing the repository?

Source: Nathaniel S. Woodward et al., *Fine-tuning small reasoning models for quantum field theory*, Machine Learning: Science and Technology 7 (2026) 055029, published 30 September 2026, [DOI 10.1088/2632-2153/aea39e](https://doi.org/10.1088/2632-2153/aea39e). Transfer the methods in sections 3.1–3.5, not the domain-specific fine-tuning performance claims. The paper explicitly identifies generation/filtering model bias.

Pinned research baseline: [PR #1](https://github.com/fdurieux/agentbench-lab/pull/1), merged commit [400e1b6](https://github.com/fdurieux/agentbench-lab/commit/400e1b63ce62027c668c37e943b04f0472092d8a). See [full fit/gap](../../research/deterministic-workload-generation/FIT-GAP.md), [coverage evidence](../../research/deterministic-workload-generation/coverage.json) and [offline instructions](../../research/deterministic-workload-generation/README.md).

## Method

![Generator architecture](diagrams/generator-architecture.svg)

The mortgage policy evaluates loan status, amount, exact valid calendar dates, a 14-calendar-day inclusive notice requirement, then weekend adjustment (no public holidays). Ordered rule failures determine the expected reason. The generator enumerates 3 statuses × 8 amount boundaries × 19 date scenarios × 12 calendar anchors = 5,472 cases, 2,736 per public split. It uses exact JSON agreement of an ordered datetime oracle and a separate integer Gregorian arithmetic / failure-priority oracle; the 13 original literal fixtures cross-check both. Stable IDs and an anchor-level seeded split support reproducibility; the case schema remains unchanged.

## Research transfer and fit/gap

| Finding | Transfer | Gap |
| --- | --- | --- |
| Verifiable task contracts and multi-point grading | Exact response contract plus boundary combinations | Not proof of all implementations |
| Separate domain and operational difficulty | Calendar strata and rule-interaction labels | Single policy domain; not a validated domain ladder |
| Structured seeds, repetition avoidance | Enumerated grid, content hashing, grouped split | Near-equivalent cases remain correlated |
| Independent verification | Two algorithms, regression fixtures and mutation testing | Shared interpretation; no independent human review |
| Human-adapted vs synthetic evaluation | Keep original regression suite separate | Original fixtures are also synthetic |
| Model-selection bias warning | No LLM-generated or filtered answers | Hand-designed cases and mutants still bias evaluation |

RL/SFT are outside this research's scope. Neither model accuracy nor actual difficulty has been empirically measured.

## Mutation evidence

![Known mutation detection](diagrams/mutation-coverage.svg)

| Suite | Known mutations detected |
| --- | ---: |
| Original regression, all cases | 17/23 (73.9%) |
| Full research visible | 22/23 |
| Full research public holdout | 23/23 |
| Compact visible (draft PR #2) | 22/23 |
| Compact public holdout (draft PR #2) | 23/23 |

These are reported offline experiment results from PRs #1 and #2, not new executions during documentation work. A mutation is detected if at least one case mismatches or the candidate raises an exception. Detection is not an exhaustive correctness guarantee. The original research reported six missed mutations; these included one-cent amount, empty-balance, negative/zero notice, century-date, unpadded date and invalid-request handling. The initial holdout missed weekend-before-notice and the public anchor selection was adjusted during development. Treat this as a development suite optimized on known mutations, not independent proof of model discrimination.

## Difficulty and compact follow-up

![Difficulty distribution](diagrams/difficulty-distribution.svg)

| Suite | Easy | Medium | Hard | Total |
| --- | ---: | ---: | ---: | ---: |
| Full visible | 21 | 1,083 | 1,632 | 2,736 |
| Full holdout | 21 | 1,083 | 1,632 | 2,736 |
| Compact visible | 12 | 18 | 18 | 48 |
| Compact holdout | 12 | 42 | 42 | 96 |

Easy denotes other simple/ordinary cases; medium covers boundaries, weekend/malformed dates or special calendar families; hard denotes multiple failing rule categories. These are structural labels, not observed difficulty. The full suite overrepresents competing rejection conditions. Compact selection uses fixed quotas, public mutation witnesses, scheduled-outcome floors, diversity features and deterministic hash tie-breaks. It is 97.4% smaller than the full suite and preserves known public mutation detection.

![Three-tier benchmark architecture](diagrams/three-tier-benchmark.svg)

The compact work is a separate [draft PR #2](https://github.com/fdurieux/agentbench-lab/pull/2), not a change to the original research or default scorer. Its private holdout and hash-bound per-attempt reporting are described in the [architecture decision record](../architecture/workload-evaluation-architecture.md). Private mutation detection has not been demonstrated; integration requires a capable sandbox host. No paid model calls were made in the reported experiment.

## Conversation decisions in order

1. Request an offline prototype and ZIP with tests, not repo modifications.
2. Archive the research on a dedicated branch and draft PR; merge it separately as a stable baseline.
3. Proceed with compact selection, private holdouts, integration and calibration as separate implementation work.
4. Preserve the conversation's technical substance and visuals in a docs-only change.

This is a distilled technical record, not a complete chat export. No private evaluation material or unrelated conversation content is included. See the architecture record for open gates and roadmap.
