# No off at negative price

## Concept

Peter's rule (2026-12-03), for the Home Assistant app `forbrugsstyring`: a load must never be
switched off while the price is negative. Today the scheduler can plan an off period over a
negative-price quarter: at rebound above 1 a flat negative price even favours it (round 1 of
`feat/rebound-above-one`, answer (a)), and at rebound ≤ 1 an off run can span a negative
quarter when the prices around it vary. Peter delegated the design; decided: an option on
`Load` in `energy_optimization.interruptible`.

- `Load` gains a keyword field with a default that keeps today's behaviour (e.g.
  `allow_off_at_negative_price: bool = True`). With it off, the scheduler plans no off quarter
  whose price is negative (< 0; a price of exactly 0 is not negative).
- The rule is built into which arcs exist, like the other limits, so the plan, the saving and
  the reason all agree with what will happen.
- History is still a commitment: an off run in progress continues to its minimum off run
  (device protection) even into a negative quarter, but is never extended past it into one.
- No new reason code unless the rounds find one needed.

- Branch: `feat/no-off-at-negative-price`
- Bump: `minor` (0.3.0 → 0.4.0): a new optional field with a default; every existing caller
  keeps working.

## Scout findings

### Building blocks
- `Load` (`interruptible/model.py:102-139`): fields `limits`, `rebound` (119),
  `min_saving_percent=0.0` (120), `power_kw=None` (121); validation in `__post_init__`
  (~126-139) with `check_number`, `fail`, `set_field`; a bool goes through `common.check_bool`.
  Docstring Attributes at `:107-114`; showcase `main()` at ~191-207.
- `schedule()` builds `prices: list[float]` per consecutive quarter (`scheduler.py:483-488`);
  `_arcs` gets it (`:167-173`, prefix sums `:179-181`), so quarter t's price is `prices[t]`.
- Off arcs (`scheduler.py:199-208`): off quarters `[start, end)`; skip the arc (and `break` the
  length loop, longer runs contain the same quarter) when an off quarter is negative — a prefix
  count of negative quarters makes it cheap. Tail quarters `[end, end+tail)` may be negative.
- Run arcs (`scheduler.py:214-250`): `_run_arcs` gets only `prefix`, not `prices`; extras are
  `[0]` under FORCED_ON/MAX_OFF_RUN/WINDOW_BUDGET, else `shortest = max(0, min_off_run - run)`
  (`:236`) and every longer `extra` with `extra+tail <= horizon` (`:238-249`). Keep `shortest`;
  drop longer extras whose off quarters `[0, extra)` include a negative price.
- `_past_horizon` (`:253-261`) credits no off quarter past the horizon: no check needed there.
  End-of-horizon guard (`:159-163`) unaffected. `_figures` (`:567-596`), level 2 (`:505-513`),
  `_facts`/`_windows` need no change (fewer off arcs is always within the limits).
- Reasons (`_guard` `:138-164`, `_reason` `:421-460`, choice `:529-538`): with the option a
  negative current quarter gets no off arc, so it falls to PLANNED_ON / NO_SAVING. A new
  ReasonCode member would need `result.py`, the texts and the exact-member test in
  `tests/test_interruptible_result.py`.

### Risks
- No infeasibility from the filter: on arcs exist for every quarter (`scheduler.py:185/187`) and
  a run arc (`shortest` or 0) is always kept; window rows (`:113-135`) are upper bounds. Never
  filter `shortest`.
- `_run_arc` cost (`:221`), `_past_horizon` (`:253-261`) and `_figures` (`:581-595`) stay right
  when arcs are only dropped. Keep the always-on baseline unconstrained (`:589-595`), or the
  saving figures become inconsistent.
- A forced continuation can be off at a negative quarter: allowed by the rule; test it and say
  so in the docstring.
- `price < 0`: 0 and -0.0 stay allowed; no `copysign`/`signbit`; `tol` (`:498`) not involved.
- Unpriced gaps never enter `prices` (`:483-488`); nothing to filter.
- Fewer arcs, no slowdown; use a prefix count of negatives (O(1) per arc), not a rescan.
- `tests/test_interruptible_model.py:288` pins `Load`'s field list
  `["limits", "rebound", "min_saving_percent", "power_kw"]`: update it; add the field last with
  a default so positional callers (`tests/test_interruptible_schedule.py:87`) keep working.

### Conventions
- The only bool check is `check_bool("force_on", self.force_on)` (`model.py:180`), a bare call;
  `check_bool` is already imported (`model.py:19`). Add the new check at the end of
  `Load.__post_init__` (`:123-139`), document it in `Attributes:` (`:105-115`).
- Model tests: `# --- Load ---` section (`:179`); default test (e.g. `:326`), parametrized
  bad-value test asserting `field_of(error) == …` (`:334-338`); bool precedent
  `test_snapshot_force_on_must_be_a_bool` with `[1, 0, None, "yes"]` (`:406-410`).
- Schedule tests: `snap()` (`:74-91`) gets a keyword with a default; oracle `keeps_limits`
  (`:139-197`, extra-arg pattern `force_on` at `:146`), `plan_cost` (`:200-219`), `best_plan`
  (`:222-252`, fallback `:234-244`, `min()` at `:246`); `Case` (`:255-264`) and `cases()`
  (`:267-284`, prices `st.integers(-3, 9)` at `:275`, `force_on` drawn at `:283`);
  `solve_case` (`:287-296`); call sites in T1 (`:310`, `:322`), T2 (`:354`), `oracle_matches`
  (`:1419`), and the properties at `:1023`, `:1707`. The oracle must allow the forced
  continuation off at a negative quarter, exactly as the module does.
- `scheduler.main()` gets a third case with a negative price and the option set, in showcase
  form (python.md `:30-126`). The `schedule` docstring is updated.

### Fit
- Filter arcs, no new MILP rows: the model is a path over pre-built arcs
  (`scheduler.py:167-211`); filtering only removes arcs, all-on stays feasible, the cost and
  saving maths (`:204-207`) and `min_saving_percent` apply to the arcs that remain.
- Run arcs: keep `[0, shortest)` even when negative; drop `extra > shortest` with a negative
  price in `[shortest, extra)`; `extras=[0]` cases (`:238-243`) unchanged.
- `_guard` (`:138-164`) needs no change; FORCED_ON wins first (`:146`). History: only
  `facts.run` matters, past prices are not looked at.
- No new ReasonCode: the choice at `:529-538` gives PLANNED_ON or NO_SAVING; a new member would
  break `tests/test_interruptible_result.py:21` and exhaustive callers. Texts at `:431-458`.
