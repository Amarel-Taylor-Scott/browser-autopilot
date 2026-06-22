"""The runner — executes a plan, records events, and self-heals failures.

For each step it tries the action; on failure it screenshots, diagnoses, and (if
the diagnosis says so) tunes the step and retries. Everything is captured in a
``RunReport`` for later rendering.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field, replace
from typing import Callable, Optional

from .drivers import BrowserDriver, StepError
from .plan import Plan, Step
from .troubleshoot import Diagnosis, apply_strategy, diagnose

# An optional hook: (step, error_text, diagnosis) -> extra advice string.
ProposeFix = Callable[[Step, str, Diagnosis], str]


@dataclass
class StepResult:
    step: Step
    status: str             # "ok" | "failed"
    attempts: int
    error: str = ""
    diagnosis: Optional[Diagnosis] = None
    screenshot: str = ""


@dataclass
class RunReport:
    title: str
    success: bool
    steps: list[StepResult] = field(default_factory=list)
    events: list[dict] = field(default_factory=list)
    video_path: str = ""
    artifacts_dir: str = ""

    @property
    def healed(self) -> int:
        """Steps that ultimately passed but needed more than one attempt."""
        return sum(1 for s in self.steps if s.status == "ok" and s.attempts > 1)


def _slug(text: str) -> str:
    return "".join(c if c.isalnum() else "-" for c in text)[:40].strip("-") or "step"


def run(
    plan: Plan,
    driver: BrowserDriver,
    *,
    max_retries: int = 2,
    stop_on_failure: bool = True,
    artifacts_dir: str = "",
    propose_fix: Optional[ProposeFix] = None,
) -> RunReport:
    report = RunReport(title=plan.title, success=True, artifacts_dir=artifacts_dir)
    events = report.events

    if artifacts_dir:
        os.makedirs(artifacts_dir, exist_ok=True)

    driver.start()
    try:
        for index, step in enumerate(plan.steps):
            result = _run_step(driver, step, index, max_retries, artifacts_dir,
                               propose_fix, events)
            report.steps.append(result)
            if result.status == "failed":
                report.success = False
                if stop_on_failure:
                    events.append({"seq": len(events) + 1, "type": "run_aborted",
                                   "reason": "stop_on_failure"})
                    break
    finally:
        driver.stop()
        report.video_path = getattr(driver, "video_path", "") or ""

    events.append({"seq": len(events) + 1, "type": "run_finished",
                   "success": report.success})
    return report


def _run_step(driver, step, index, max_retries, artifacts_dir, propose_fix, events):
    retries = 0
    current = step
    attempt = 0
    while True:
        attempt += 1
        label = current.label or current.describe()
        events.append({"seq": len(events) + 1, "type": "step_start",
                       "index": index, "label": label, "attempt": attempt})
        try:
            driver.execute(current)
            events.append({"seq": len(events) + 1, "type": "step_ok",
                           "index": index, "label": label, "attempt": attempt})
            return StepResult(step=current, status="ok", attempts=attempt)
        except StepError as exc:
            error = str(exc)
            shot = ""
            if artifacts_dir:
                target = os.path.join(artifacts_dir, f"fail-{index}-{_slug(label)}-{attempt}.png")
                try:
                    shot = driver.screenshot(target) or ""
                except Exception:
                    shot = ""
            diag = diagnose(current, error, attempt)
            if propose_fix is not None:
                try:
                    diag = replace(diag, proposal=propose_fix(current, error, diag) or "")
                except Exception:
                    pass
            events.append({"seq": len(events) + 1, "type": "step_failed",
                           "index": index, "label": label, "attempt": attempt,
                           "category": diag.category.value, "error": error})
            allowed = min(max_retries, diag.retry.max_retries)
            if diag.retry.should_retry and retries < allowed:
                retries += 1
                current = apply_strategy(current, diag.retry)
                events.append({"seq": len(events) + 1, "type": "retry",
                               "index": index, "label": label, "attempt": attempt,
                               "strategy": diag.retry.note})
                continue
            return StepResult(step=current, status="failed", attempts=attempt,
                              error=error, diagnosis=diag, screenshot=shot)
