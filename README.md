# 🛩️ browser-autopilot

[![CI](https://github.com/Amarel-Taylor-Scott/browser-autopilot/actions/workflows/ci.yml/badge.svg)](https://github.com/Amarel-Taylor-Scott/browser-autopilot/actions/workflows/ci.yml)
![python](https://img.shields.io/badge/python-3.10%2B-blue)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**LLM browser automation that records the session and troubleshoots itself.**

Write a declarative plan of browser steps; `browser-autopilot` runs it, **records
a video** of the session (plus per-failure screenshots and a full event
timeline), and when a step fails it **diagnoses the failure**, explains the likely
cause, suggests concrete fixes, and **auto-heals flaky steps** by tuning and
retrying them. The diagnosis engine is deterministic (no API key needed), and an
optional hook lets an LLM add richer, context-aware advice.

> The core (plan model, troubleshooter, runner, reporting) is pure-Python and
> fully tested **without a browser**. Live runs use Playwright (an optional extra).

## Why it's different

Most automation just throws a stack trace when a selector breaks. This tells you
*what kind* of failure it was and *what to do about it* — and quietly retries the
ones that are worth retrying:

```
3. ✅ click #login (after 3 attempts)        ← flaky timeout, self-healed
4. ❌ assert_text h1 = 'Welcome'
   - assertion — An assertion about the page did not hold.
   - likely cause: The page content differs from what the plan expected.
   - suggestions:
     - Confirm the expected text/state is correct
     - Capture a screenshot to inspect the real page
     - Update the assertion or the upstream steps
```

Assertion/bot-block failures are **not** retried (they need a human or a data
fix); timeouts, missing selectors, off-screen elements, detached nodes, and
navigation errors **are** retried with a tailored strategy.

## Install

```bash
pip install -e .                       # core (stdlib only) — dry-run + diagnosis
pip install -e '.[playwright]'         # add live browser support
playwright install chromium            # one-time browser download
```

## Quick start

```bash
browser-autopilot demo                 # self-healing demo — no browser needed
browser-autopilot run examples/login_flow.json --dry-run
browser-autopilot run plan.json --headed --record-dir ./video --artifacts ./shots
browser-autopilot run plan.json --json --report run.json
browser-autopilot doctor               # is Playwright set up?
```

`run` exits `0` on success, `1` on failure — handy in CI.

## Plan format

A plan is plain JSON (hand-write it, generate it, or have an LLM emit it):

```json
{
  "title": "login flow",
  "steps": [
    { "action": "goto", "target": "https://example.com", "label": "open" },
    { "action": "fill", "target": "#email", "value": "me@example.com" },
    { "action": "click", "target": "button[type=submit]", "timeout_ms": 8000 },
    { "action": "wait_for", "target": "#dashboard" },
    { "action": "assert_text", "target": "h1", "value": "Dashboard" }
  ]
}
```

Actions: `goto`, `click`, `fill`, `wait_for`, `assert_text`, `screenshot`.

## Use it as a library

```python
from browser_autopilot import Plan, Step, ActionType, run, DryRunDriver

plan = Plan("smoke", [Step(ActionType.goto, "https://example.com")])
report = run(plan, DryRunDriver(), max_retries=2)
print(report.success, report.healed)
```

### Plug in an LLM for richer fixes

```python
def propose_fix(step, error, diagnosis):
    # call your model with (step, error, diagnosis) and return a suggestion string
    return my_llm(f"Step {step.describe()} failed: {error}. {diagnosis.summary}")

report = run(plan, driver, propose_fix=propose_fix)
```

The deterministic diagnosis always runs; `propose_fix` only *augments* it, so the
tool works with or without a model.

## How the troubleshooter works

1. The driver raises with the underlying error text.
2. `classify()` maps it to a `FailureCategory` (timeout, selector-not-found,
   not-visible, detached, navigation, assertion, blocked, unknown).
3. `diagnose()` returns a summary, likely cause, suggestions, and a
   `RetryStrategy` (e.g. double the timeout, wait for network idle, scroll into
   view, re-query, back off).
4. The runner applies the strategy to a copy of the step and retries — up to the
   smaller of `--max-retries` and the strategy's own cap.

## Recording & artifacts

- **Video** of the whole session (live runs, via `--record-dir`).
- **Screenshots** captured automatically on each failure (`--artifacts`).
- **Event timeline** of every attempt/retry in the JSON report.

## Analog 0-100 Calibration and Multi-Silo Org Brain Integration

- **Continuous calibration**: Pair `browser-autopilot`'s deterministic failure taxonomy and healed-step timelines with continuous `0-100` analog confidence calibration (`70%` default usable confidence floor) so flaky UI retries are distinguished from hard assertion or bot-block stops.
- **Agent discovery files**: Machine-readable agent metadata lives in [SKILL.md](SKILL.md), [llms.txt](llms.txt), and [ATTRIBUTION_AND_PRIOR_ART.md](ATTRIBUTION_AND_PRIOR_ART.md).
- **Multi-Silo Org Brain**: Index JSON run reports, failure screenshots, and QA playbooks across repos with [org-brain-generator](https://github.com/Amarel-Taylor-Scott/org-brain-generator) (`v0.8.0`), or try the free Multi-Silo Org Brain and 0-100 Org Grader at [teleionlabs.com](https://teleionlabs.com/) and [app.teleionlabs.com/grader](https://app.teleionlabs.com/grader).

## License

[MIT](LICENSE) © Amarel Taylor Scott.
