# Devlog

One entry per version, newest first: what changed, then the files it touched. `/finish`
writes each entry in the commit that opens the pull request.

## 0.4.0 — 2026-12-03

An interruptible load can now be told never to switch off while the price is negative:
`Load` has a new last field, `allow_off_at_negative_price` (default `True`, so existing
callers behave as before). With `False` the scheduler plans no off period over a quarter
priced below 0; an off run already in progress still continues to its minimum, and never
beyond it. The `main()` showcase gains a case that prints both settings on flat negative prices.

Files:
- `src/energy_optimization/interruptible/model.py`, `src/energy_optimization/interruptible/scheduler.py`
- `tests/test_interruptible_model.py`, `tests/test_interruptible_schedule.py`
- `development/` (the feature's state)
- `STRUCTURE.md`, `README.md`, `DEVLOG.md`, `pyproject.toml`

## 0.3.0 — 2026-12-02

An interruptible load's `rebound` may now be anything from 0 to 2, where it used to stop at 1.
A rebound above 1 means the quarters after an off period cost more than the off period saved,
so the scheduler only switches off when the price drop is large enough; flat positive prices
keep the load on, and a value above 2 is still refused with a `ConfigError` naming `rebound`.
The scheduler itself is unchanged; only the bound in `Load` moved.

Files:
- `src/energy_optimization/interruptible/model.py`
- `tests/test_interruptible_model.py`, `tests/test_interruptible_schedule.py`
- `development/` (the feature's state)
- `STRUCTURE.md`, `README.md`, `DEVLOG.md`, `pyproject.toml`

## 0.2.1 — 2026-11-20

Test runs now report their progress live, as in template 0.2.4. A small pytest plugin,
`pytest_progress.py`, loaded for every run by `-p pytest_progress` in `pyproject.toml`'s `addopts`, keeps
`.pytest_cache/progress.json` current while tests run: how many were collected, how many are
done, passed, failed and skipped, the test running now, and whether the run has finished. The
`feature-band` mod (0.3.0) reads it and draws a bar above the round and step bars, so step 7
of a round and the final check show where they are. Nothing in the agents or workflows
changes: any pytest run in the repo writes the file, it is ignored by git, and a file that
cannot be written never fails a run.

Files:
- `.claude/hooks/pytest_progress.py`, `tests/test_pytest_progress.py`
- `CLAUDE.md`, `STRUCTURE.md`, `README.md`, `DEVLOG.md`, `pyproject.toml`

## 0.2.0 — 2026-11-09

The EV planner can now prefer charging early. A new setting, `Settings.waiting_premium_per_hour` (0 to 1, default 0), adds a premium per hour of waiting to positive prices of planned quarters, so a slightly dearer early quarter can beat a cheaper late one; zero and negative prices are unweighted and only the planner's lowest-price level is affected. `optimize` takes it as an optional last argument, `decide` passes the setting on, and the codec writes the key and accepts it omitted. With 0 every decision is identical to before.

Files:
- `src/energy_optimization/ev/` — `model.py`, `optimize.py`, `decide.py`, `codec.py`
- `tests/` — `test_ev_model.py`, `test_ev_optimize.py`, `test_ev_decide.py`, `test_ev_codec.py`
- `STRUCTURE.md`, `README.md`, `DEVLOG.md`, `DEVELOPMENT.md`, `pyproject.toml`
- `development/` — the feature's plan file

## 0.1.2 — 2026-11-09

The concept conversation asks one question at a time, as in template 0.2.1. In `/feature`
every turn that waits for the user ends on exactly one question, never a list, and the four
repo scouts no longer write into the chat: a report that arrives while a question is open is
noted in `BRIEF.md` under `## Scout findings`, the turn ends without a message, and the
findings shape the next question once the user answers. The rounds are proposed only after
every report is in. `/fix` asks its intake and its agreement the same way.

Files:
- `.claude/skills/feature/SKILL.md`, `.claude/skills/fix/SKILL.md`
- `README.md`, `DEVLOG.md`, `pyproject.toml`

## 0.1.1 — 2026-11-09

Replaces the ten-step plan-file pipeline with the one from `petermads123/template`: features
are agreed in `/feature`, split into rounds that each run as the `round` workflow on their own
agents, and closed by `/finish`; bugs start with `/fix` and its `diagnose` workflow. State
moves from numbered plan files to `BRIEF.md`, `brief.json` and `round.json` per feature. A
round runs only the tests its change can affect (`select_tests.py`); CI runs the whole suite,
and `check_sync.py`, on every pull request. No package code changes.

Files:
- `.claude/skills/` — `feature`, `fix`, `round`, `finish` replace the fourteen old skills
- `.claude/agents/` — the template's seventeen pipeline agents replace the five old ones
- `.claude/workflows/` — `diagnose.js`, `round.js`, `final.js`
- `.claude/hooks/` — `dev_state.py`, `check_sync.py`, `select_tests.py` added, `session_brief.py`, `guard_git.py`, `lint_py.py` updated, `plan_state.py`, `stop_gate.py` removed
- `.claude/rules/python.md`, `.claude/settings.json`, `.gitignore`
- `tests/` — `test_dev_state.py`, `test_session_brief.py`, `test_check_sync.py`, `test_select_tests.py` added, `test_plan_state.py`, `test_stop_gate.py` removed
- `.github/workflows/check.yml`
- `development/README.md` added, `development/TEMPLATE.md` removed
- `CLAUDE.md`, `STRUCTURE.md`, `README.md`, `DEVLOG.md`, `DEVELOPMENT.md`, `pyproject.toml`

Versions up to 0.1.0 predate this log; their history is in git and under `development/`.
