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
