"""Unit tests — exercise the full troubleshoot/retry loop with no browser."""

from __future__ import annotations

import json

from browser_autopilot import (ActionType, DryRunDriver, Plan, Step, classify,
                               diagnose, run)
from browser_autopilot.report import to_json, to_markdown
from browser_autopilot.troubleshoot import FailureCategory


def test_plan_json_roundtrip():
    plan = Plan("t", [Step(ActionType.goto, "https://x.test", label="open"),
                      Step(ActionType.click, "#go", label="go")])
    back = Plan.from_json(plan.to_json())
    assert back.title == "t"
    assert [s.to_dict() for s in back.steps] == [s.to_dict() for s in plan.steps]


def test_classify_categories():
    assert classify("Timeout 30000ms exceeded") is FailureCategory.timeout
    assert classify("waiting for selector '#x' failed") is FailureCategory.selector_not_found
    assert classify("net::ERR_NAME_NOT_RESOLVED") is FailureCategory.navigation
    assert classify("element is not visible") is FailureCategory.not_visible
    assert classify("element is detached from the DOM") is FailureCategory.detached
    assert classify("assertion failed: expected 'Hi'") is FailureCategory.assertion
    assert classify("Please solve the CAPTCHA") is FailureCategory.blocked
    assert classify("kaboom") is FailureCategory.unknown


def test_diagnose_retry_flags():
    step = Step(ActionType.click, "#x", timeout_ms=5000)
    timeout = diagnose(step, "Timeout 5000ms exceeded")
    assert timeout.retry.should_retry is True
    assert timeout.retry.timeout_ms == 10000  # doubled
    asrt = diagnose(step, "assertion failed: expected 'Welcome'")
    assert asrt.retry.should_retry is False  # logic failures aren't auto-retried


def test_runner_heals_flaky_step():
    plan = Plan("heal", [Step(ActionType.click, "#go", label="go")])
    driver = DryRunDriver(fail_script={"go": ("Timeout 10000ms exceeded.", 2)})
    report = run(plan, driver, max_retries=2)
    assert report.success is True
    assert report.steps[0].status == "ok"
    assert report.steps[0].attempts == 3  # failed twice, third try heals
    assert report.healed == 1


def test_runner_does_not_retry_assertion():
    plan = Plan("assert", [Step(ActionType.assert_text, "h1", "Welcome", label="chk")])
    driver = DryRunDriver(fail_script={"chk": ("assertion failed: expected 'Welcome'", 5)})
    report = run(plan, driver, max_retries=3, stop_on_failure=False)
    assert report.success is False
    r = report.steps[0]
    assert r.status == "failed"
    assert r.attempts == 1  # no auto-retry
    assert r.diagnosis.category is FailureCategory.assertion


def test_runner_stop_on_failure():
    plan = Plan("stop", [
        Step(ActionType.click, "#a", label="a"),
        Step(ActionType.click, "#b", label="b"),
        Step(ActionType.click, "#c", label="c"),
    ])
    driver = DryRunDriver(fail_script={"b": ("net::ERR_CONNECTION_REFUSED", 9)})
    report = run(plan, driver, max_retries=1, stop_on_failure=True)
    assert report.success is False
    # step 'a' ok, 'b' failed -> 'c' never runs
    assert [s.step.label for s in report.steps] == ["a", "b"]


def test_propose_fix_hook_runs():
    plan = Plan("hook", [Step(ActionType.click, "#go", label="go")])
    driver = DryRunDriver(fail_script={"go": ("assertion failed: nope", 9)})

    def propose(step, err, diag):
        return f"LLM: check {step.target}"

    report = run(plan, driver, stop_on_failure=False, propose_fix=propose)
    assert report.steps[0].diagnosis.proposal == "LLM: check #go"


def test_report_renders():
    plan = Plan("r", [Step(ActionType.click, "#go", label="go")])
    driver = DryRunDriver(fail_script={"go": ("Timeout exceeded", 1)})
    report = run(plan, driver, max_retries=2)
    md = to_markdown(report)
    assert "# Browser Autopilot run" in md
    assert "PASSED" in md
    data = json.loads(to_json(report))
    assert data["success"] is True
    assert data["steps"][0]["attempts"] == 2


def test_demo_builds_and_runs():
    from browser_autopilot.cli import build_demo
    plan, driver = build_demo()
    report = run(plan, driver, max_retries=2, stop_on_failure=False)
    # login heals, welcome-check fails -> overall failure with a useful diagnosis
    assert report.success is False
    by_label = {s.step.label: s for s in report.steps}
    assert by_label["login"].status == "ok"
    assert by_label["login"].attempts == 3
    assert by_label["welcome-check"].status == "failed"
    assert by_label["welcome-check"].diagnosis.category is FailureCategory.assertion
