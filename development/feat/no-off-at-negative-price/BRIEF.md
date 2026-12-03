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
