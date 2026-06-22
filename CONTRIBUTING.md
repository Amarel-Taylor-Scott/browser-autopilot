# Contributing

Thanks for helping improve **browser-autopilot**!

## Dev setup

```bash
pip install -e ".[dev]"      # core + pytest/ruff (no browser needed)
pytest -q                    # the whole suite runs offline via the dry-run driver
```

For the live Playwright path: `pip install -e '.[playwright]' && playwright install chromium`.

## Where to add things

- **New failure signatures / fixes** → `browser_autopilot/troubleshoot.py`
  (add a keyword rule in `_RULES`, text in `_TEXT`, and a `RetryStrategy`).
- **New actions** → `browser_autopilot/plan.py` (`ActionType`) and both drivers
  in `browser_autopilot/drivers.py`.
- Keep the **core dependency-free**; Playwright stays an optional extra so tests
  and CI run without a browser.

## Quality bar

- Add/extend tests in `tests/` — exercise new behavior through `DryRunDriver`.
- `pytest -q` must pass; `python -m compileall browser_autopilot` clean.
- Be honest about what requires a real browser vs. what runs in dry-run.
