# Working on agentbench-lab

agentbench-lab is public. Everything in it is synthetic.

## Checks

```bash
python3 -m unittest discover -s tests
```

- The scorer's sandbox needs Linux with bubblewrap, prlimit and `/usr/bin/python3`.
  - Without it, the sandbox tests skip and say why, for example on macOS. Run them in a Debian bookworm container with `--privileged`.
  - CI (`.github/workflows/tests.yml`) sets `AGENTBENCH_REQUIRE_SANDBOX=1`, so a missing sandbox fails there.
- A pull request merges only with every test passing on its head. Say in the pull request which checks ran and where.

## Rules

1. **No paid model call** without the repository owner's written authorisation. It must first be quoted verbatim in an authorisation amendment under `docs/research/`, with the model and a spend cap. Tests and CI use fixture models only, and never read an API key.
2. **Pre-registration first.** A run's hypotheses, arms, bars and stop rules are merged before its first call.
   - They are never edited afterwards. A change is a new dated amendment, labelled post-data if any result already exists.
   - Bars are never chosen after seeing results.
3. **Freeze.** While a registered run is in progress or awaiting its findings, do not change the files its amendments freeze.
   - For phase 2 these are `profiler/`, `research/execution-pattern-phase2/` and `research/execution-pattern-phase1b/oracle.py`.
   - A fix goes in after the findings note, under a new amendment, and a rerun is a new run.
4. **Private stays private.** Keys, private workloads, holdout cases, traces and per-run results live outside the repository (for example `~/.agentbench-private/`) and are never committed or uploaded. Only aggregate findings notes come into the repository.
5. **No names outside the synthetic domain.** No employer, client or bank names, and no names of the owner's other private projects.
6. **Verify external facts** (model prices, API behaviour, standards) against the primary source. Say which source you checked.
