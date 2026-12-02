# Rebound above one

## Goal

`Load.rebound` in `energy_optimization.interruptible` accepts [0, 2] instead of [0, 1]. A
rebound above 1 models a load that uses more energy in the on-quarters after an off period
than it saved while off, so the scheduler plans an off period only when the prices it avoids
are clearly higher than the catch-up cost. The caller is the Home Assistant app
`forbrugsstyring` (`petermads123/home-assistant`), whose user wants up to 200 % so a nearly
flat price saves nothing.

## Out of scope

- Any change to the scheduler's arithmetic: it is already linear in `rebound`
  (`scheduler.py:197-208`, `:221`, `:261`, `:581`).
- New reason codes or texts; changing how negative savings are reported.
- An unbounded rebound; the upper bound is 2.
- The caller's change in `home-assistant` (its own pull request after this release).
- STRUCTURE.md, README.md, DEVLOG.md and the version: written by `/finish`.

## Acceptance criteria

- **F1** `Load` accepts `rebound` in [0, 2] (ints and floats, stored as float) and refuses
  everything outside, NaN, inf, bools, `None` and strings with `ConfigError` naming `rebound`;
  the message reads `must be within 0..2, got <value>`.
- **F2** At rebound above 1 the scheduler plans an off period only when it saves: flat positive
  prices at rebound 2 stay on (NO_SAVING), a large enough price drop is still used, a too small
  one is not. Flat negative prices at rebound 2 do plan off periods (the extra catch-up lands on
  negative prices), and the plan equals the brute-force oracle (round 1, answer (a)).
- **F3** The hypothesis properties (no limit broken; plan equals the brute-force oracle) also
  draw rebound 1.5 and 2.0 and pass.
- **F4** Nothing changes for rebound ≤ 1: every existing test passes unchanged, except the
  deliberate move of `1.0000001` and `2` from refused to accepted in
  `tests/test_interruptible_model.py`.
- **F5** The version is raised to 0.3.0 (minor).

## Rounds

### Round 1 — Rebound 0..2 (`rebound-0-2`)

- Scope: the check and docstring in `src/energy_optimization/interruptible/model.py`
  (`Load`); tests in `tests/test_interruptible_model.py` (accept 1.0000001, 1.5, 2, 2.0;
  refuse 2.0000001, 3; rename the reject test to `..._outside_zero_to_two`) and
  `tests/test_interruptible_schedule.py` (draw 1.5 and 2.0 in `cases()`; r=2 cases: flat
  positive and flat negative stay on, a large enough drop used and a too small one not, a
  negative tail against the oracle, a forced continuation of an off run in progress with a
  negative `saving_percent`, the 192-quarter timing test at r=2).
- Depends on: nothing.

## Building blocks and risks

- Reuse `check_number` and `fail` (`model.py:126-128`); bounds are inline literals in the
  existing style, message format `must be within A..B, got {value}` (`ev/model.py:227`).
- Docstring `model.py:107-109` calls rebound a share; reword: the energy coming back as a
  multiple of the energy not used while off, 1 all of it, above 1 more than was saved, 0 a true
  saving.
- New property draws stay dyadic (1.5, 2.0) to avoid float-tie mismatches between module and
  oracle (shared `tol`, `scheduler.py:498`, tests `:135-136`).
- Forced run arcs (`scheduler.py:221`) are not filtered by saving, so a continuation can cost
  more than always-on; `saving_percent` may be negative (`scheduler.py:541-551`, already legal
  per `result.py:66,72`).
- Negative tail prices: a larger rebound makes a negative tail more attractive; that is the
  correct linear result, pinned against the oracle.

## Decisions

- Route `/feature`, not `/fix`: the [0, 1] bound is documented and tested, so this is a
  behaviour change, not a defect.
- Bump `minor` (0.3.0): wider accepted input, no caller breaks.
- Upper bound 2 (the caller's 200 %), an inline literal like the existing bounds.
- One round.
- Flat negative prices at r > 1 plan off periods; no scheduler rule against it (round 1, step 1,
  answer (a): the maths stays linear and unchanged).
- Moving `1.0000001` and `2` to accepted is a deliberate spec change, recorded in the round log.

## Scout findings

### Building blocks
- The only range check is `src/energy_optimization/interruptible/model.py:126-128`
  (`check_number`, then `fail("rebound", "must be within 0..1, got …")`); reuse `check_number`
  and `fail`, no new helper. Docstring `model.py:107-109` ("The share, in [0, 1] …") needs
  rewording: above 1 it is no longer a share.
- Scheduler uses rebound only linearly: `scheduler.py:197-208` (off arcs; an arc exists only if
  `saving > tol and saving >= threshold * abs(span)`), `:221` (`_run_arc`), `:261`
  (`_past_horizon`), `:581` (history constant). No `<= 1` assumption found there.
- Reason texts (`scheduler.py:458`, NO_SAVING) need no change; `result.py` has no rebound text.
- Showcases `model.py:190` (0.8) and `scheduler.py:612` (0.9) need no change.
- STRUCTURE.md:272 (`rebound` in [0, 1]) is rewritten by `/finish`; README/DEVLOG have no
  `rebound` text.

### Conventions
- Bounds are inline literals, message `must be within A..B, got {value}` (also
  `ev/model.py:227`): new text `must be within 0..2, got {rebound}`.
- `tests/test_interruptible_model.py:182-187` accept test, parametrized `[0, 0.0, 0.5, 1, 1.0]`,
  asserts value and `type(...) is float`; `:190-196` reject test
  `test_load_rejects_rebound_outside_zero_to_one` over
  `[-1e-12, 1.0000001, -1, 2, nan, inf, True, None, "0.5"]`, asserts `field_of(error) == "rebound"`.
  Moving 1.0000001 and 2 to accepted is a deliberate spec change (python.md:159-160: record it
  in the round log); rename to `..._zero_to_two`, add 2.0000001 and 3 as refused.
- `tests/test_interruptible_schedule.py:280` hypothesis `cases()` draws
  `st.sampled_from([0.0, 0.25, 0.5, 1.0])`; the brute-force oracle (`:144-216`, e.g. `:179`) is
  linear in rebound and needs no change. Hand-checked cases at `:371-384`, T3 flat price at r=1
  `:394-429`, T6 clipped run `:576-650`; new tests follow `test_tN_...` naming.

### Risks
- Keep new property draws dyadic (1.5, 2.0): module and oracle share `tol = 1e-9 * max(1, sum|p|)`
  (`scheduler.py:498`, tests `:135-136`); values like 1.3 risk float-tie mismatches.
- Larger rebound only prunes off arcs, so solve time should not rise; one T13 (192 quarters)
  run at r=2 is worth having.
- Negative prices: a negative tail makes cost more negative as rebound grows, so r=2 amplifies
  turning off to pull the rebound onto negative quarters (already so at r=1). Pin flat positive at r=2
  (stays on), flat negative at r=2 (plans off; superseded by answer (a)) and a negative tail
  against the oracle.
- Figures: `_past_horizon` and the history constant scale with rebound, so `saving_percent` of
  a forced continuation can go further negative at r=2; add an r=2 case to T6.
- Caller: forbrugsstyring must pin the new version before sending rebound > 1.

### Fit
- The scheduler maths is linear in `rebound` and holds on (1, 2]; the only hard bound is
  `model.py:107` (docstring) and `:127-128` (check). The scheduler has no check of its own.
- Run arcs (`scheduler.py:221`) are not filtered by saving: a forced continuation of an off run
  in progress is always kept, so a plan can cost more than always-on (already possible at
  r ≤ 1, more common at r > 1).
- `scheduler.py:541-551`: `difference = always - planned` unclamped, `percent` over
  `abs(always)`, only `abs(difference) <= tol` snaps to 0.0; `result.py:66,72` do not promise
  non-negative savings. So a negative `saving_percent` is already a legal output.
- Reason texts `scheduler.py:421-460` never mention rebound; NO_SAVING reads fine at high rebound.
