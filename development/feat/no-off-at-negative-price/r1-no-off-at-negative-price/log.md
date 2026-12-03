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

## 2. Plan

### Modules

| File | Change | Purpose |
|---|---|---|
| `src/energy_optimization/interruptible/model.py` | change | `Load.allow_off_at_negative_price`, its `check_bool`, the `Attributes:` entry |
| `src/energy_optimization/interruptible/scheduler.py` | change | negative-quarter prefix count; filter off arcs in `_arcs` and run extensions in `_run_arcs`; module and `schedule` docstrings; a third `main()` case |
| `tests/test_interruptible_model.py` | change | field, default, positional use, refusals, check order; the pinned field list gains the name |
| `tests/test_interruptible_schedule.py` | change | oracle rule, `Case`/`cases()` and `snap()` carry the option, T1 extra assertion, hand-checked cases, showcase line |

No other module changes: `result.py`, `__init__.py` (re-exports `Load` already), `common`, `ev` stay as they are.

### Signatures

Public (binding; what STRUCTURE.md will list):

```python
@dataclass(frozen=True)
class Load:
    limits: Limits
    rebound: float
    min_saving_percent: float = 0.0
    power_kw: float | None = None
    allow_off_at_negative_price: bool = True
    # __post_init__(self) -> None
    # Raises ConfigError("allow_off_at_negative_price", ...) for a non-bool,
    # checked last, after every existing check (so an earlier bad field is named first).
```

STRUCTURE.md row becomes: `Load(limits: Limits, rebound: float, min_saving_percent: float = 0.0, power_kw: float | None = None, allow_off_at_negative_price: bool = True)` — "`False`: never planned off in a quarter priced below 0, except the forced minimum of an off run in progress".

```python
def schedule(snapshot: LoadSnapshot) -> LoadSchedule
```
Unchanged signature, return type and `Raises:` (`SolverError` as today). Docstring gains: with
`snapshot.load.allow_off_at_negative_price` False no off period covers a quarter with
`price < 0`, except the forced continuation `[0, max(0, min_off_run - run))` of an off run in
progress, which is never extended into a negative quarter beyond that minimum.

`def main() -> None` (scheduler) — unchanged signature, third case added.

Private (implementer's freedom within this shape):

- `_arcs(snapshot, facts, prices, guard, tol) -> list[_Arc]` — unchanged signature; builds
  `negative: list[int]` (prefix count, `negative[t+1] = negative[t] + (prices[t] < 0)`).
- `_run_arcs(snapshot: LoadSnapshot, facts: _Facts, prefix: list[float], negative: list[int], guard: ReasonCode | None, horizon: int) -> list[_Arc]` — gains `negative`.

### Implementation guide

1. `model.py`: add `allow_off_at_negative_price: bool = True` as the last field of `Load`;
   document it under `Attributes:` (False: never planned off in a quarter priced below 0;
   0 and -0.0 are not negative; an off run in progress still runs to its minimum). At the end
   of `__post_init__` (after the `power_kw` block) add
   `check_bool("allow_off_at_negative_price", self.allow_off_at_negative_price)` (already
   imported). Verify: `python -m energy_optimization.interruptible.model` runs; the model
   tests pass except the pinned list.
2. `scheduler.py` `_arcs`: after `prefix`, build `negative = [0]` and append
   `negative[-1] + (1 if price < 0 else 0)` per price (strict `<`, so -0.0 and 0 count as not
   negative). Let `blocked = not load.allow_off_at_negative_price`. In the length loop, after
   the existing `end + tail > horizon` break, add
   `if blocked and negative[end] > negative[start]: break` (a longer run from the same start
   holds the same quarter). The tail `[end, end + tail)` is not checked. Pass `negative` to
   `_run_arcs`.
3. `scheduler.py` `_run_arcs`: take `negative`; leave the `extras = [0]` branch and
   `shortest` untouched; in the comprehension of longer extras add the condition
   `not blocked or negative[extra] == negative[shortest]` (off quarters `[shortest, extra)`
   inside the horizon; `extra + tail <= horizon` keeps the index valid). Never filter
   `shortest`. Do not touch `_run_arc`, `_past_horizon`, `_figures`, `_guard`, `_windows`,
   `_Program`, the reason choice.
4. Docstrings: module docstring one sentence (the option removes off arcs and run
   extensions covering a negative quarter); `schedule` docstring as in Signatures.
5. `scheduler.main()`: third case in showcase form after the forced case — named variables
   for a short price list containing a negative quarter where the default would plan off
   (e.g. a cheap stretch with one negative quarter, or a flat negative price at rebound 2),
   `allow_off_at_negative_price = False`, a new `Load`/`LoadSnapshot`, `result = schedule(...)`,
   then a labelled print, e.g.
   `print(f"no off at negative price: {plan}  ({result.reason.code})")`. Keep the existing
   two prints' text unchanged. Verify: `python -m energy_optimization.interruptible.scheduler`.
6. Run `ruff check .`, `ruff format --check .`, `mypy`, and
   `pytest tests/test_interruptible_model.py tests/test_interruptible_schedule.py`; only the
   pinned field list may fail before tests are written (step 6 of the round updates it).

### Test intents

`tests/test_interruptible_model.py`, `Load`:
- Default is `True` with two positional args; `Load(limits, 1.0, 0.0, None, False)` stores
  `False`; keyword `True`/`False` stored as given (AC1).
- The pinned field list at about line 288 becomes
  `["limits", "rebound", "min_saving_percent", "power_kw", "allow_off_at_negative_price"]`,
  with the default `True` asserted (AC1, AC6).
- Parametrized `[1, 0, None, "yes"]` (plus `1.0` and `np.bool_` are optional extras) raise
  `ConfigError` with `field == "allow_off_at_negative_price"` (AC2).
- `rebound=3` with a bad option names `rebound`; a bad `power_kw` with a bad option names
  `power_kw` (AC2, check order).
- Frozen: assignment raises `FrozenInstanceError` (existing pattern).

`tests/test_interruptible_schedule.py`:
- Helpers: `snap()` and `run()` gain keyword `allow_negative_off: bool = True` passed as
  `allow_off_at_negative_price` to `Load`; existing positional calls unchanged (AC6).
- Oracle: `keeps_limits` gains keyword-only `allow_negative_off: bool = True`. When False,
  an off quarter `t` with `prices[t] < 0` is refused unless `trailing_off(past) > 0`,
  `t < max(0, limits.min_off_run - run_now)` and `all(plan[: t + 1])` (the forced
  continuation). `best_plan` gains the same parameter (keyword with default `True`) and
  passes it to both `keeps_limits` calls (strict and lenient) (AC7).
- `Case` gains `allow_negative_off: bool`; `cases()` draws `st.booleans()`; `solve_case`
  passes it. T1 passes it to `keeps_limits` and asserts directly: when False, every plan
  quarter with `state is OFF and price < 0` lies inside the forced continuation (run in
  progress, index `< shortest`, all earlier quarters off). T2 passes it to `best_plan`.
  The T11 and high-rebound properties that reuse `cases()` pass it through to `run` and the
  oracle so they stay consistent. Keep the existing `max_examples` (AC7, AC6).
- Hand-checked (AC3): a cheap stretch with a single negative quarter where the default plans
  that quarter OFF (assert that first) gives no OFF at a negative price with False, that
  quarter ON; a flat negative price at `rebound=2` (default plans off, cf.
  `test_r2_flat_negative_prices_plan_off_periods_like_the_oracle`) gives all ON with False,
  reason `PLANNED_ON` or `NO_SAVING`; also every plan equals `best_plan(..., allow_negative_off=False)`.
- Forced continuation (AC4): history ending in an off run shorter than `min_off_run`
  (e.g. `lim(4, 4, 4, 1, 3)`, history `"+-"`, shortest 2) with a negative price inside
  `[0, 2)` and a price shape where the default extends the run into a negative quarter at
  index ≥ 2 (e.g. high rebound with a very negative quarter right after it, such as
  `[-1, 1, -1, -50, 1]` at `rebound=1`; the test writer confirms the default extends it):
  with False the first two quarters are OFF, the reason is `MIN_OFF_RUN`, and no OFF quarter
  from index 2 on has a negative price; the default's plan is asserted to differ.
- Zero (AC5): a case whose default plan has off quarters priced `0.0`, and the same with
  `-0.0`, gives an equal `LoadSchedule` with False and with True.
- Default unchanged (AC6): a negative-price case gives an equal `LoadSchedule` for the option
  omitted and explicit `True`; the existing suite passes untouched.
- Showcase (AC8): `test_showcase_runs` additionally asserts the third case's label is
  printed; the existing assertions stay.
- Purity/determinism: a repeated call with False returns an equal result and leaves the
  snapshot unchanged (cheap extension of the T9 pattern).

### Criteria map

| AC | Steps | Tests |
|---|---|---|
| AC1 | 1 | model: default, positional, pinned field list |
| AC2 | 1 | model: parametrized refusals, check order |
| AC3 | 2, 3 | schedule: cheap stretch with one negative quarter, flat negative at rebound 2; T1 direct assertion |
| AC4 | 3 | schedule: forced continuation through a negative quarter, no extension into one; oracle T2 on run-in-progress cases |
| AC5 | 2 (strict `<`) | schedule: 0 and -0.0 plan alike under both settings |
| AC6 | 1 (last field, default), 2-3 (filter only when False) | whole existing suite; omitted vs explicit True; pinned list the only edit |
| AC7 | 2, 3 | T1 and T2 with `cases()` drawing the option; oracle rule |
| AC8 | 1, 5 | `test_showcase_runs` (scheduler) and the model showcase test |
| AC9 | 6 | ruff, format, mypy, selected tests (step 7) |

## 3. Implement

Done as planned, no deviations.

- `model.py`: `Load.allow_off_at_negative_price: bool = True` (last), documented, `check_bool` at the end of `__post_init__`.
- `scheduler.py`: `_arcs` builds a prefix count `negative` (strict `price < 0`) and breaks the length loop when an off quarter is negative (option False); `_run_arcs` takes `negative` and keeps `shortest` always, dropping longer extras whose `[shortest, extra)` holds a negative quarter; module and `schedule` docstrings; third `main()` case.
- Ran both showcases. Ruff clean. Pytest: only the pinned field list test fails (expected, step 6). mypy reports one error in `tests/test_interruptible_model.py:272` (`Load(**dict[str, float])` now sees a bool-typed 3rd/4th param); step 6 must fix that test typing.

### Changes

- `energy_optimization.interruptible.model.Load(limits: Limits, rebound: float, min_saving_percent: float = 0.0, power_kw: float | None = None, allow_off_at_negative_price: bool = True)`: new last field; `False` means never planned off in a quarter priced below 0, except the forced minimum of an off run in progress; non-bool raises `ConfigError` naming the field, checked last.
- `energy_optimization.interruptible.scheduler.schedule(snapshot: LoadSnapshot) -> LoadSchedule`: signature unchanged; honours the option; docstring updated.
- `energy_optimization.interruptible.scheduler.main() -> None`: third showcase case.
- Private: `_run_arcs(snapshot, facts, prefix, negative: list[int], guard, horizon) -> list[_Arc]` gained `negative`.

## 4. Verify

Scope mode. `ruff format`, `ruff check --fix` clean; `mypy` had one error (`tests/test_interruptible_model.py:272`, `Load(**dict[str, float])` against the new bool field), fixed by passing the two fields explicitly. All three tools now clean.

Review units:
1. `Load` and its validation (`model.py`: `allow_off_at_negative_price`, `Load.__post_init__`)
2. Off-arc filtering (`scheduler.py`: `_arcs`, `_run_arcs`, negative prefix count)
3. `schedule` behaviour and docstring (forced-continuation exception)
4. `scheduler.main` third showcase case

## 4. Verify (apply)

- Finding (minor, scheduler `main()` third case showed identical plans): fixed. The case is now a flat -2.0 price at rebound 2.0, printed with the option True and False; the plans differ (off allowed plans offs, restricted stays all on). ruff, format and mypy clean; `main()` runs.

## 5. Test design

Cases (deduplicated across the four lenses):
- Model: default True, positional False, keyword True stored as bool; pinned field list; non-bool refusals (1, 0, None, "yes", 1.0, "", [], np.True_) naming the field; check order (rebound, power_kw, min_saving_percent first); frozen; public re-export.
- Schedule, option False: single negative quarter in a cheap stretch; flat negative at rebound 2 (lengths 1, 4, 16, and via the public import); tiny negatives (-1e-12, -5e-324); 0.0 and -0.0 equal under both settings; forced continuation (history "+-", prices [-1,1,-1,-50,1]; [-5,-5,3,3]; run equal to and longer than min_off_run); guards (force_on, MAX_OFF_RUN, WINDOW_BUDGET) equal to True; horizon edges; all-negative with tight limits and with a forced run; negative tail after an off arc; run-extension edge; min_saving_percent; figures (always-on baseline unconstrained, saving 0 when all ON); omitted vs explicit True; purity.
- Hypothesis T1/T2 with the option drawn and the oracle applying the rule incl. forced continuation; T13 timing with the option False.
- Showcases of scheduler and model.
Dropped as duplicates: the repeated "purity" and "default vs True" variants are folded into one test each.

## 6. Write tests

- `tests/test_interruptible_model.py`: default, positional and keyword storage, pinned field list, refusals (1, 0, None, "yes", 1.0, "", [], np.True_), check order, frozen, public re-export; the signature pin gained the new name.
- `tests/test_interruptible_schedule.py`: oracle (`keeps_limits`, `best_plan`) applies the rule incl. forced continuation; `snap()`/`run()` take `allow_negative_off`; `Case`/`cases()` draw it; T1 asserts negative OFF only inside the forced continuation; T2 passes it to the oracle; ~30 hand-checked tests (single negative quarter, flat negative, tiny negatives, 0/-0.0, forced continuation and its boundaries, guards, short horizons, tight limits, tails, min saving, figures, purity, public package, T13 timing with the option False); showcase asserts the third case.
- Hand cases were confirmed against the default before asserting a difference.
- Result: 364 passed in the two files; ruff and mypy clean. No failures to report.

## 7. Run tests

- 2026-12-03: selected 4 of 18: tests/test_common.py (imports energy_optimization.interruptible.model), tests/test_interruptible_model.py (changed), tests/test_interruptible_result.py (imports energy_optimization.interruptible.model), tests/test_interruptible_schedule.py (changed); 442 passed; ruff check, ruff format --check, mypy clean

## 8. Concept check

- checker 1: pass. Meets its concept; model field last with default and bool check; scheduler `_arcs` and `_run_arcs` filters as planned; baseline untouched; showcase third case differs by setting; 442 passed, ruff and mypy clean at the gate.
- checker 2: pass. Meets concept and acceptance criteria; 364 tests in the model and schedule files pass; showcase prints the new case; nothing out of scope touched.
- checker 3: pass. No blocking gap; AC3, AC6 and AC7 rest on the 48 negative/forced tests and the logged gate results. Version bump is for /finish.

Majority: pass (3 of 3).

## 9. Close

Round 1 merged into feat/no-off-at-negative-price.
