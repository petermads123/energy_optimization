# Rebound above one

## Concept

`Load.rebound` in `energy_optimization.interruptible` is limited to [0, 1] today
(`model.py:126-128`, tested by `tests/test_interruptible_model.py:191`). Allow [0, 2].

A rebound above 1 means the load uses more energy in the on-quarters after an off period
than it saved while off. The scheduler's arc cost already scales linearly with `rebound`
(`scheduler.py:197-204`, `:221`, `:261`, `:581`), so a value above 1 makes it plan an off
period only when the prices it avoids are clearly higher than the catch-up cost.

The caller is the Home Assistant app `forbrugsstyring` (repo `petermads123/home-assistant`),
whose user wants up to 200 % so that a nearly flat price saves nothing.

- Branch: `feat/rebound-above-one`
- Bump: `minor` — a wider accepted input range; every existing caller keeps working.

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
  turning off to pull the rebound onto negative quarters (already so at r=1). Pin flat positive
  and flat negative at r=2 (stay on) and a negative tail against the oracle.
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
