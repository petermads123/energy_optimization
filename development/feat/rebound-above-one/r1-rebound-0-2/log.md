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
