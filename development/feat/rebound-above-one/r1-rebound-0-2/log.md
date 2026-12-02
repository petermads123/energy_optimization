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
