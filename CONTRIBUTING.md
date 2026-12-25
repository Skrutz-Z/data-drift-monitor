# Contributing

Thanks for considering a change. The project is small on purpose, so changes
that keep it simple and well tested are the easiest to accept.

## Setup

```bash
pip install -e ".[dev]"
```

## Before opening a pull request

```bash
ruff check src tests
ruff format --check src tests
pytest -q
```

## Guidelines

- Keep statistical functions in `stats.py` pure: no file access, no printing.
- Every new statistic needs a test on synthetic data with a known answer.
- Explain any new threshold in the README, and note why it was chosen.
- Update `docs/ARCHITECTURE.md` when you add a module or change the data flow.
- Add a line to `CHANGELOG.md` under "Unreleased".
- Do not change the exit-code contract without a major version bump.
