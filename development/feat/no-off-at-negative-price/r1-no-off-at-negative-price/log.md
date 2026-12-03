# Round 1 — No off at negative price

Load.allow_off_at_negative_price; arc filters in the scheduler; oracle and tests.

## 1. Conceptualize

### Goal

`Load` gains `allow_off_at_negative_price: bool = True`. With `False`, `schedule` never plans
an interruptible load off in a quarter priced below 0, except the forced minimum of an off
run already in progress; with the default every plan is exactly 0.3.0's.

### In scope

- `interruptible/model.py`: the field, last in `Load`, default `True`; `check_bool` at the end
  of `Load.__post_init__`; the `Attributes:` docstring.
- `interruptible/scheduler.py`:
  - `_arcs`: with the option `False`, an off arc `[start, end)` is not built when any of its
    off quarters has `prices[t] < 0` (a prefix count of negative quarters, O(1) per arc; the
    length loop may `break`, since a longer run from the same start contains the same
    quarter). Tail quarters `[end, end + tail)` may be negative.
  - `_run_arcs`: `shortest` is always kept (also when `[0, shortest)` holds a negative
    quarter); a longer `extra` is dropped when a quarter in `[shortest, extra)` is negative.
    The `extras = [0]` branches are unchanged. `_run_arcs` gets what it needs (prices or the
    negative-count prefix) as a private-signature change.
  - The `schedule` docstring states the rule and the forced-continuation exception; a third
    `main()` case in showcase form: a load with a negative quarter and the option `False`.
- Tests: `tests/test_interruptible_model.py` (the field, default, refusals, the pinned field
  list at about line 288 gaining the name) and `tests/test_interruptible_schedule.py` (the
  oracle mirroring the rule including the forced continuation, `Case`/`cases()` drawing the
  option, a `snap()` keyword with default `True`, the hand-checked cases below).

### Out of scope

- New MILP rows, solver options, a new `ReasonCode` member or new reason texts
  (a negative current quarter gives PLANNED_ON or NO_SAVING as today).
- The always-on baseline in the figures (`_figures`): stays unconstrained.
- Unpriced quarters and quarters past the horizon (never in `prices`); `_past_horizon`.
- `ev`, `common`, the codec, `interruptible/result.py`.
- The caller in `petermads123/home-assistant`.
- STRUCTURE.md, README.md, DEVLOG.md and the version 0.4.0 (F5): `/finish`.

### Acceptance criteria

- **AC1** `Load(limits, rebound)` has `allow_off_at_negative_price is True`;
  `[f.name for f in dataclasses.fields(Load)] == ["limits", "rebound", "min_saving_percent",
  "power_kw", "allow_off_at_negative_price"]`; `Load(limits, 1.0, 0.0, None, False)` stores
  `False` positionally.
- **AC2** `Load(..., allow_off_at_negative_price=v)` for `v` in `1`, `0`, `None`, `"yes"`
  raises `ConfigError` with `field == "allow_off_at_negative_price"`; a bad earlier field
  (e.g. `rebound=3`) is still the one named.
- **AC3** With `False` and no off run in progress, no quarter of `schedule(...).plan` with
  `state == OFF` has `price < 0`. Hand-checked: a single negative quarter inside a cheap
  stretch that 0.3.0 would switch off is planned ON; a flat negative price at `rebound=2`
  (where 0.3.0 plans off) gives a plan all ON and the current quarter ON with reason
  PLANNED_ON or NO_SAVING.
- **AC4** Forced continuation: with `False`, history ending in an off run shorter than
  `min_off_run` and a negative price within `[0, shortest)`, the plan keeps those quarters OFF
  (reason MIN_OFF_RUN for the current quarter) and has no OFF quarter at a negative price from
  `shortest` on, even where 0.3.0 extends the run into it.
- **AC5** A price of `0` or `-0.0` is not negative: with `False`, a case whose off quarters
  are priced 0 or -0.0 plans the same as with `True`.
- **AC6** With the default (`True`, omitted or explicit), every existing test in
  `tests/test_interruptible_schedule.py` and `tests/test_interruptible_model.py` passes
  unchanged except the pinned field list; a hand case with negative prices gives an equal
  `LoadSchedule` for omitted and explicit `True`.
- **AC7** The hypothesis properties draw the option: T1 (no limit broken) additionally
  asserts no OFF quarter at a negative price beyond the forced minimum when `False`; T2 (plan
  equals the brute-force oracle) holds with the oracle applying the same rule, forced
  continuation included.
- **AC8** `python -m energy_optimization.interruptible.scheduler` runs and prints a third
  case with a negative quarter and the option `False`; `python -m
  energy_optimization.interruptible.model` still runs.
- **AC9** `ruff check .`, `ruff format --check .`, `mypy` and the selected tests pass.

### Risks

- Never drop the `shortest` run arc or the on arcs: the path must stay feasible (all-on and
  the forced minimum always exist). Window rows are upper bounds, so removing arcs cannot make
  the model infeasible.
- `price < 0` strictly; no `signbit`/`copysign`, and `tol` plays no part in the test.
- `_figures`' always-on baseline stays unconstrained, or the saving figures become
  inconsistent.
- The oracle must allow exactly the forced continuation `[0, shortest)` off at a negative
  price and nothing beyond, or T2 fails on run-in-progress cases; mind the `extras = [0]`
  branches (FORCED_ON, MAX_OFF_RUN, WINDOW_BUDGET, `longest < shortest`).
- Hypothesis cases: drawing a bool adds a dimension; keep the existing example budget and
  performance (T13 192-quarter timing) intact.
- Positional callers (`tests/test_interruptible_schedule.py` `snap()`) keep working only if
  the field is last with a default.
