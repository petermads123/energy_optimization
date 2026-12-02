# Round 1 — Rebound 0..2

Load.rebound accepts 0..2; docstring and tests, r=2 cases and wider property draws.

## 1. Conceptualize

Stopped with a question before writing the concept. BRIEF F2 says flat *negative* prices at
rebound 2 stay on (NO_SAVING), but the scheduler's unchanged arithmetic (out of scope per the
BRIEF) gives an off arc a saving of `L * p * (1 - r)` at a flat price `p`, which is positive for
`p < 0` and `r > 1`. Checked by running `schedule` on 8 quarters at -2.0, limits (4, 8, 8, 1, 1),
with rebound forced past the validator: r = 1.0 gives `++++++++` / `no_saving` / 0.0 %; r = 2.0
gives `----+--+` / `planned_off` / 75.0 %. Flat positive prices at r = 2 do stay on
(saving `L * p * (1 - r) < 0`). F2 and "no arithmetic change" cannot both hold; asked which wins.

## Answers

- **Step 1 (Conceptualize)** — Q: BRIEF F2 says flat negative prices at rebound 2 stay on, but
  with the scheduler maths unchanged an off period at a flat price p saves L·p·(1−r), positive
  for p<0 and r>1 (8 quarters at −2.0, r=2 plans `----+--+`). Keep the maths (a) or add a
  scheduler rule (b)?
  A: **(a)**, answered by the main session from BRIEF.md: Out of scope excludes any change to
  the scheduler's arithmetic, and Building blocks and risks call the negative-tail effect "the
  correct linear result". Replace that part of F2: flat negative prices at r=2 plan off periods,
  and the plan equals the brute-force oracle. Flat positive prices at r=2 still stay on
  (NO_SAVING). BRIEF.md F2 is corrected on the feature branch after the round.

### Concept (resumed after the answer)

**Goal.** `Load.rebound` accepts any number in [0, 2], so a caller can model a load that uses
more energy after an off period than it saved; the scheduler, unchanged, then plans an off
period only when the linear cost model says it saves, and the tests pin that at r = 1.5 and 2.

**In scope**
- `src/energy_optimization/interruptible/model.py`, `Load.__post_init__`: the bound `0 <= rebound <= 2`,
  message `must be within 0..2, got {rebound}`, still through `check_number` and `fail`.
- The `Load` docstring: rebound is the energy coming back after an off period as a multiple of
  the energy not used while off; 1 is all of it, above 1 more than was saved, 0 a true saving;
  in [0, 2].
- `tests/test_interruptible_model.py`: accept test widened to 1.0000001, 1.5, 2, 2.0; reject
  test renamed `test_load_rejects_rebound_outside_zero_to_two`, 1.0000001 and 2 removed,
  2.0000001 and 3 added. This move of 1.0000001 and 2 from refused to accepted is a deliberate
  spec change (BRIEF Decisions), recorded here.
- `tests/test_interruptible_schedule.py`: `cases()` draws rebound from
  `[0.0, 0.25, 0.5, 1.0, 1.5, 2.0]`; new r > 1 tests (flat positive, flat negative, price drops
  either side of the break-even, a negative tail, a forced continuation, the 192-quarter timing).

**Out of scope**
- Any change to `scheduler.py` or `result.py` (arithmetic, reason codes, texts, how a negative
  saving is reported). No new scheduler rule for flat negative prices (answer (a)).
- A bound above 2 or an unbounded rebound; the `ev` core.
- STRUCTURE.md, README.md, DEVLOG.md, the version 0.3.0 (F5): `/finish`.
- Correcting BRIEF.md F2: the main session, on the feature branch after the round.
- The caller `forbrugsstyring` in `home-assistant`.

**Acceptance criteria**
- **AC1** `Load(limits, r)` succeeds for `r` in `0, 0.0, 0.5, 1, 1.0, 1.0000001, 1.5, 2, 2.0`;
  `load.rebound == r` and `type(load.rebound) is float`.
- **AC2** `Load(limits, r)` raises `ConfigError` with `field == "rebound"` for `-1e-12, -1,
  2.0000001, 3, nan, inf, True, None, "0.5"`; for an out-of-range number `str(error)` is
  `rebound: must be within 0..2, got <value>` (e.g. `rebound: must be within 0..2, got 3.0` for 3).
- **AC3** The `Load` docstring no longer says "share, in [0, 1]"; it states the range [0, 2]
  and what 0, 1 and above 1 mean. `git diff` of the round touches no file under
  `src/energy_optimization/` other than `interruptible/model.py`.
- **AC4** Flat positive prices at r = 2 (and at r = 1.5), no history: `schedule` returns an
  all-on plan, state ON, reason `NO_SAVING`, `saving_percent == 0.0`.
- **AC5** Flat negative prices at r = 2: `schedule` plans at least one off quarter, and the
  plan equals the brute-force oracle in the test file (cheapest, then fewest off, then earliest).
  This replaces BRIEF F2's "flat negative stays on" per the binding answer (a).
- **AC6** Price drop at r = 2, hand-checked and equal to the oracle: when the avoided price
  exceeds twice the price of the quarters taking the rebound (by a clear margin), an off
  period is planned (`PLANNED_OFF` or `PLANNED_ON` with off quarters in the plan); when it is
  below twice that price (e.g. 1.5 times) the plan is all on with `NO_SAVING`. The same
  "below twice" prices at r = 1 do plan an off period, showing the rebound is what decides.
- **AC7** A negative price tail at r = 2: the plan equals the oracle (pinned with explicit
  prices and the expected shape).
- **AC8** A forced continuation of an off run in progress (history ending in an off run below
  `min_off_run`) at r = 2 with `power_kw` set: the run continues to M, `saving_percent < 0`,
  `planned_cost > always_on_cost`, `saving < 0`, all equal to a hand calculation.
- **AC9** The hypothesis properties T1 (no limit broken, counting history) and T2 (plan equals
  the oracle) and the T11 minimum-saving property run over cases drawing rebound 1.5 and 2.0
  and pass; the oracle itself is unchanged.
- **AC10** The 192-quarter T13 timing test also runs at r = 2 (five seeds) within 10 s each.
- **AC11** Every pre-existing test in `tests/test_interruptible_*.py` and the rest of the suite
  passes unchanged, apart from the two rebound tests in AC1/AC2 (F4); `ruff check .`,
  `ruff format --check .` and `mypy` are clean.

**Risks**
- Float ties: keep property draws dyadic (1.5, 2.0); module and oracle share
  `tol = 1e-9 * max(1, sum|p|)`. Hand cases should use prices with an exact binary
  representation and a clear margin from the break-even, not a tie at exactly 2x.
- AC6's break-even is not exactly "p_high = 2 p_low" when the rebound spreads over N
  on-quarters at different prices, or the off period's span crosses the horizon end
  (`_past_horizon` charges rebound past it): the planner should derive each hand case from
  the arc saving formula (`scheduler.py:197-208`) and confirm it against the oracle, not guess.
- AC5 and AC7: off periods at negative prices are now *attractive* at r > 1; the expected shape
  must come from the oracle with the end-of-horizon rule (last N quarters on) and the limits.
- AC8: `_run_arc` (`scheduler.py:221`) is not filtered by saving and the history constant
  (`:581`) scales with rebound; the negative figures must be computed by hand from those.
- Existing tests named `..._full_rebound_...` at r = 1 must stay untouched.
- Hypothesis run time grows with the wider draw; keep `max_examples` and horizons as they are.

## 2. Plan

All figures below were computed by running `schedule` and the test file's `best_plan` oracle
with the validator bypassed (rebound set past the old 0..1 check), and agree with the arc
formulas in `scheduler.py:197-208`, `:221`, `:261`, `:581`. Module and oracle agree on every
case.

### Modules

| File | Change | Purpose |
|---|---|---|
| `src/energy_optimization/interruptible/model.py` | change | `Load.__post_init__` bound 0..2; `Load` docstring reworded |
| `tests/test_interruptible_model.py` | change | the two rebound tests: accept/refuse sets, rename, message check |
| `tests/test_interruptible_schedule.py` | change | `cases()` draws 1.5 and 2.0; new r > 1 tests (AC4-AC8, AC10) |

No other file under `src/` changes (`scheduler.py`, `result.py`, `__init__.py`, the
showcases at `model.py:190` and `scheduler.py:612` stay as they are).

### Signatures

No public signature is added or changed. Binding as it stands, with the new contract:

- `Load(limits: Limits, rebound: float, min_saving_percent: float = 0.0, power_kw: float | None = None)`
  — frozen dataclass. `rebound` in [0, 2], an int or float, stored as `float`.
  Raises `ConfigError` (field `"limits"`, `"rebound"`, `"min_saving_percent"`, `"power_kw"`,
  checked in that order, unchanged). For `rebound`: a bool, `None`, a non-number, NaN or inf
  is refused by `check_number` with its existing message; a finite number outside [0, 2] with
  `"must be within 0..2, got {rebound}"` where `{rebound}` is the float from `check_number`
  (so `str(err) == "rebound: must be within 0..2, got 3.0"` for 3).

For `/finish`: STRUCTURE.md's `Load` row changes "`rebound` in [0, 1]" to "`rebound` in [0, 2]".

### Implementation guide

1. `model.py` `Load.__post_init__`: change `if not 0 <= rebound <= 1:` to
   `if not 0 <= rebound <= 2:` and the message to `f"must be within 0..2, got {rebound}"`.
   Bound stays an inline literal; nothing else in the method moves. Verify:
   `python -c "from energy_optimization.interruptible import *; print(Load(Limits(1,1,1), 2).rebound)"`
   prints `2.0`; `Load(Limits(1,1,1), 3)` raises `rebound: must be within 0..2, got 3.0`.
2. `model.py` `Load` docstring, the `rebound:` entry: replace "The share, in [0, 1], ..." with
   wording to this effect: "The energy used again in the on-quarters right after an off
   period, as a multiple of the energy not used while off, in [0, 2]: 0 is a true saving,
   1 everything coming back, above 1 more coming back than was saved." No "share", no
   "[0, 1]". Verify: `ruff check .`, `ruff format --check .`, `mypy` clean;
   `python -m energy_optimization.interruptible.model` runs.
3. `tests/test_interruptible_model.py`:
   - `test_load_accepts_rebound_boundaries_as_floats`: parametrize
     `[0, 0.0, 0.5, 1, 1.0, 1.0000001, 1.5, 2, 2.0]`; body unchanged.
   - Rename `test_load_rejects_rebound_outside_zero_to_one` to
     `test_load_rejects_rebound_outside_zero_to_two`; parametrize
     `[-1e-12, -1, 2.0000001, 3, math.nan, math.inf, True, None, "0.5"]`; body unchanged.
   - New `test_load_rebound_out_of_range_message_names_the_bound`, parametrized
     `(-1, "-1.0"), (-1e-12, "-1e-12"), (2.0000001, "2.0000001"), (3, "3.0")`: asserts
     `str(error.value) == f"rebound: must be within 0..2, got {text}"`.
   Record in the Changes section: 1.0000001 and 2 moved from refused to accepted, deliberately
   (BRIEF Decisions; python.md "never weaken a test" does not apply to a spec change).
4. `tests/test_interruptible_schedule.py` `cases()`: rebound
   `st.sampled_from([0.0, 0.25, 0.5, 1.0, 1.5, 2.0])` (dyadic only). Nothing else in
   `cases()`, the oracle (`keeps_limits`, `plan_cost`, `best_plan`) or the `@settings` of
   T1/T2/T11 changes. Verify: `pytest tests/test_interruptible_schedule.py -k "t1_ or t2_ or t11_every"`.
5. `tests/test_interruptible_schedule.py`: add the r > 1 tests below in a new section
   `# --- rebound above one -----...` placed before the T13 section, names `test_r2_...`, using
   the existing helpers `run`, `shape`, `lim`, `hist`, `best_plan`. Do not edit any existing
   test (the r = 1 `test_t3_flat_negative_price_with_full_rebound_stays_on` stays).
6. Add `test_t13_a_192_quarter_horizon_at_rebound_two_solves_within_ten_seconds`, seeds 1-5,
   the same body as the existing T13 test with rebound `2.0` (existing test untouched).
7. Run `ruff check .`, `ruff format --check .`, `mypy`, `pytest tests/test_interruptible_model.py tests/test_interruptible_schedule.py`,
   then the full `pytest`.

### Test intents

`Load` (model):
- AC1: every value in `0, 0.0, 0.5, 1, 1.0, 1.0000001, 1.5, 2, 2.0` accepted, equal, stored as `float`.
- AC2: every value in `-1e-12, -1, 2.0000001, 3, nan, inf, True, None, "0.5"` refused naming
  `rebound`; the exact message for out-of-range numbers.

`schedule` (scheduler), each new test also asserting `plan == best_plan(...)` where marked:
- AC4 `test_r2_flat_positive_prices_stay_on` parametrized rebound `1.5, 2.0`:
  `[2.0] * 8`, `lim(4, 8, 8, 1, 1)`, no history → shape `"++++++++"`, `NO_SAVING`,
  `saving_percent == 0.0`, state ON.
- AC5 `test_r2_flat_negative_prices_plan_off_periods_like_the_oracle`: `[-2.0] * 8`,
  `lim(4, 8, 8, 1, 1)`, r = 2 → shape `"----+--+"`, `PLANNED_OFF`, `saving_percent == approx(75.0)`,
  plan equals oracle. (Replaces BRIEF F2's "flat negative stays on", answer (a).)
- AC6 `test_r2_price_drop_used_only_above_twice_the_rebound_price`, `lim(1, 1, 1, 0, 1)`:
  `[5.0, 2.0]` at r = 2 → `"-+"`, `PLANNED_OFF`, `saving_percent == approx(100 / 7)`
  (saving 5 − 2·2 = 1 of 7); `[3.0, 2.0]` at r = 2 → `"++"`, `NO_SAVING`, 0.0 (saving
  3 − 4 = −1); `[3.0, 2.0]` at r = 1 → `"-+"`, `approx(20.0)`. Each equal to the oracle.
- AC7 `test_r2_negative_tail_matches_the_oracle`: `[2.0, -1.5, -1.0, -1.0, 2.0]`,
  `lim(1, 2, 4, 0, 1)`: r = 1 → `"-++++"`, r = 2 → `"-+-++"` (off at 2 saves
  −1 − 2·(−1) = 1 only at r > 1), both equal to the oracle; and the minimal
  `[-1.5, -1.0]`, `lim(1, 1, 1, 0, 1)`: r = 0 and 1 → `"++"` `NO_SAVING`, r = 2 → `"-+"`
  `PLANNED_OFF`, `saving_percent == approx(20.0)` (span −2.5, cost −3).
- AC8 `test_r2_forced_continuation_costs_more_than_always_on`: `[1.0] * 6`,
  `lim(4, 4, 4, 0, 4)`, history `"-"`, r = 2, `power=4.0` (scale 1) → shape `"---+++"`,
  `MIN_OFF_RUN`, `always_on_cost == approx(8.0)` (q0 1·(1+2·1) + 5), `planned_cost == approx(11.0)`
  (q3 1·(1+2·4) + 2), `saving == approx(-3.0)`, `saving_percent == approx(-37.5)`; the same at
  r = 1 gives 7.0 / 7.0 / 0.0 / 0.0 as a contrast.
- AC9: T1, T2 and the T11 property draw 1.5 and 2.0 through `cases()` and pass with the oracle
  unchanged.
- AC10: the new T13 test at r = 2, five seeds, each `< 10.0` s, 192 quarters, last 4 on,
  window budget kept.
- AC11: full suite, ruff, ruff format, mypy green; no existing test edited except the two in step 3.
- AC3: checked by reading the docstring and `git diff --stat` against `feat/rebound-above-one`
  (only `interruptible/model.py` under `src/`); no test needed.

### Criteria map

| AC | Steps | Tests / checks |
|---|---|---|
| AC1 | 1, 3 | `test_load_accepts_rebound_boundaries_as_floats` |
| AC2 | 1, 3 | `test_load_rejects_rebound_outside_zero_to_two`, `test_load_rebound_out_of_range_message_names_the_bound` |
| AC3 | 2 | docstring read; `git diff --stat` touches only `interruptible/model.py` under `src/` |
| AC4 | 1, 5 | `test_r2_flat_positive_prices_stay_on` |
| AC5 | 1, 5 | `test_r2_flat_negative_prices_plan_off_periods_like_the_oracle` |
| AC6 | 1, 5 | `test_r2_price_drop_used_only_above_twice_the_rebound_price` |
| AC7 | 1, 5 | `test_r2_negative_tail_matches_the_oracle` |
| AC8 | 1, 5 | `test_r2_forced_continuation_costs_more_than_always_on` |
| AC9 | 1, 4 | T1, T2, T11 properties over the widened `cases()` |
| AC10 | 1, 6 | `test_t13_a_192_quarter_horizon_at_rebound_two_solves_within_ten_seconds` |
| AC11 | 7 | full `pytest`, `ruff check .`, `ruff format --check .`, `mypy` |

## 3. Implement

Produced: `Load.__post_init__` bound changed to `0 <= rebound <= 2` with message
`must be within 0..2, got {rebound}`; `Load` docstring `rebound:` entry reworded (range [0, 2],
meaning of 0, 1 and above 1). Verified: `Load(Limits(1,1,1), 2).rebound` is `2.0`; rebound 3
raises `rebound: must be within 0..2, got 3.0`; `model.main()` runs; ruff, ruff format, mypy clean.

Tests (plan steps 3-6 of the implementation guide) are not written here: step 6 writes them.
Until then the two old rebound tests in `tests/test_interruptible_model.py` (accept set, and the
reject set containing 1.0000001 and 2) fail by design: that move from refused to accepted is the
deliberate spec change (BRIEF Decisions).

### Changes

- `src/energy_optimization/interruptible/model.py`: `Load(limits: Limits, rebound: float,
  min_saving_percent: float = 0.0, power_kw: float | None = None)` unchanged signature;
  `Load.__post_init__(self) -> None` now accepts `rebound` in [0, 2] (was [0, 1]).

No deviation from the plan.

## 4. Verify
Scope mode. `ruff format`, `ruff check --fix`, `ruff format --check` and `mypy` were already clean; nothing to fix.
Review units (changed public code):
1. `Load` in `src/energy_optimization/interruptible/model.py`: rebound bound 0..2 and its docstring.

Apply mode. Reviewer findings: none, so no decisions to record. ruff check, ruff format --check and mypy clean; `python -m energy_optimization.interruptible.model` still runs.

## 5. Test design
Cases (deduplicated across the four lenses):
- Load: accepted set 0, 0.0, 0.5, 1, 1.0, 1.0000001, 1.5, 2, 2.0 stored as float; refused -1e-12, -1, 2.0000001, 3, nan, inf, -inf, True, False, None, strings, list, bytes, np.float64(2.5) naming `rebound`; exact messages (`got 3.0`, `got -1e-12`, `got 2.0000001`); non-numbers not given the range message; check order (limits, rebound, min_saving_percent, power_kw); frozen; ConfigError exported and a ValueError.
- schedule at r = 1.5 and 2: flat positive stays on; flat negative equals the oracle (answer (a)); price-drop break-even; negative tail; forced continuation figures; money consistency; min_saving_percent threshold 14 / 15; end-of-horizon N; history breaking limits; zero always-on cost; no prices; force_on; naive now; purity and solver options; solver retry/failure; public-API end to end; T13 at r = 2; hypothesis T1/T2/T11 with rebound drawn up to 2.0 plus a result-contract property.
- Showcases and ev/common isolation (low).

## 6. Write tests
- `tests/test_interruptible_model.py`: the two old rebound tests replaced by the 0..2 contract (accepted set stored as float, refused set naming `rebound`, exact messages, no range message for non-numbers, numpy floats, check order, frozen and signature, common/ev isolation).
- `tests/test_interruptible_schedule.py`: `cases()` draws rebound from 0, 0.25, 0.5, 1, 1.5, 2 (T1, T2, T11 now cover it); new `test_r2_*` tests (flat positive/negative, price-drop break-even, negative tail, forced continuation figures, min-saving threshold, end of horizon, history over limits, no prices, force_on, naive now, purity, solver options and retry, result-contract property) and a T13 test at r = 2.
- Dropped as duplicates: separate "no leak into ev" showcase checks beyond the one isolation test; the showcase test already exists and is unchanged.
- Run once (venv): 303 passed in the two files; ruff, ruff format, mypy clean. No failures to report.

## 7. Run tests
- 2026-12-02: selected 4 of 18: tests/test_common.py (imports energy_optimization.interruptible.model), tests/test_interruptible_model.py (changed), tests/test_interruptible_result.py (imports energy_optimization.interruptible.model), tests/test_interruptible_schedule.py (changed). 381 passed; ruff check, ruff format --check, mypy clean.

## 8. Concept check
- checker 1: pass. Meets the concept and AC1-AC11; `Load.__post_init__` accepts [0, 2] (model.py:128-129), docstring reworded, only `interruptible/model.py` changed under `src/`. Targeted tests passed (96).
- checker 2: pass. Rebound bound and message as agreed, r>1 tests cover AC4-AC8 and AC10, `cases()` draws 1.5 and 2.0 (AC9). 303 passed in the two touched test files.
- checker 3: pass. `Load(Limits(1,1,1), 2)` gives 2.0, 3 raises `rebound: must be within 0..2, got 3.0`; r2, T13 and model tests pass (39).
- Binding answer (a) followed: flat negative prices at r=2 plan off periods and equal the oracle; flat positive stay on. BRIEF F2 is corrected by the main session after the round.

Result: 3 of 3 pass.

## 9. Close
Round 1 closed and merged into feat/rebound-above-one.
