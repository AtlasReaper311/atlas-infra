# Model assignments

Implements ADR-0021, stage 1. `policy/model-assignments.json` is one list of which model each capability uses and with which settings. It does not replace the promotion records. It says what each caller is meant to run, so a mismatch shows up as a warning instead of a surprise.

## What is in the list

1. Approved model, approval state, thinking setting, temperature, token budget and timeout, where the caller sets them.
2. What the caller does when the model is unavailable.
3. `direct_route`, always true. Every caller keeps its own route to its model.
4. Source checks: a file in the caller, a pattern, and the value it should show.
5. Known gaps: mismatches that are recorded and waiting for a decision. A recorded gap is a warning, not a failure.

## Checks

```bash
python3 scripts/model_assignments.py
python3 scripts/model_assignments.py --drift   # needs GITHUB_TOKEN, reads caller sources only
```

The first form runs in unit tests. It fails on a banned model outside an exemption, a promoted model with no promotion record, a capability with no assignment, or a missing direct route. The second form runs weekly and on demand in `model-assignments-drift.yml`. It exits 1 when a caller disagrees with the list, or when a recorded gap has closed and its entry should be removed.

## Limits

1. It reads committed defaults, not running services. A live container can still differ.
2. It does not change a caller or run an eval. Eval runs stay owner-timed.
3. Changing an approved model or setting here needs that capability's evals rerun first.
