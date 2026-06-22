"""browser-autopilot CLI — run plans, see a self-healing demo, check setup."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .__version__ import __version__
from .drivers import DryRunDriver, PlaywrightDriver
from .plan import ActionType, Plan, Step
from .report import to_json, to_markdown
from .runner import run


def build_demo() -> tuple[Plan, DryRunDriver]:
    """A self-contained scenario: a flaky step that heals + a real assertion failure."""
    plan = Plan(
        title="demo: login then verify",
        steps=[
            Step(ActionType.goto, "https://example.com", label="open"),
            Step(ActionType.fill, "#user", "demo@example.com", label="type-email"),
            Step(ActionType.click, "#login", label="login"),
            Step(ActionType.assert_text, "h1", "Welcome", label="welcome-check"),
        ],
    )
    driver = DryRunDriver(fail_script={
        # the login button "flakes" twice with a timeout, then succeeds:
        "login": ("Timeout 10000ms exceeded.", 2),
        # the page never says "Welcome" -> a genuine assertion failure (not retried):
        "welcome-check": ("assertion failed: expected 'Welcome' in element text "
                          "(got 'Example Domain')", 1),
    })
    return plan, driver


def cmd_demo(args: argparse.Namespace) -> int:
    plan, driver = build_demo()
    report = run(plan, driver, max_retries=2, stop_on_failure=False)
    print(to_markdown(report))
    return 0 if report.success else 1


def cmd_run(args: argparse.Namespace) -> int:
    plan = Plan.from_json(Path(args.plan).read_text(encoding="utf-8"))
    if args.dry_run:
        driver = DryRunDriver()
    else:
        driver = PlaywrightDriver(headless=not args.headed, record_dir=args.record_dir or "")
    report = run(plan, driver, max_retries=args.max_retries,
                 stop_on_failure=not args.keep_going,
                 artifacts_dir=args.artifacts or "")
    if args.json:
        text = to_json(report)
    else:
        text = to_markdown(report)
    if args.report:
        Path(args.report).write_text(text + "\n", encoding="utf-8")
        print(f"Wrote report to {args.report}")
    else:
        print(text)
    return 0 if report.success else 1


def cmd_doctor(_: argparse.Namespace) -> int:
    print(f"browser-autopilot {__version__}")
    try:
        import playwright  # noqa: F401
        print("playwright: installed ✅")
        print("  (if live runs fail, run: playwright install chromium)")
        return 0
    except Exception:
        print("playwright: NOT installed 🔸  (dry-run mode still works)")
        print("  install live browser support with:")
        print("    pip install 'browser-autopilot[playwright]'")
        print("    playwright install chromium")
        return 0


def cmd_version(_: argparse.Namespace) -> int:
    print(f"browser-autopilot {__version__}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="browser-autopilot",
                                description="LLM browser automation with self-troubleshooting & recording")
    p.add_argument("-V", "--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="command")

    pr = sub.add_parser("run", help="Run a plan (JSON)")
    pr.add_argument("plan", help="Path to a plan .json file")
    pr.add_argument("--dry-run", action="store_true", help="Simulate without a real browser")
    pr.add_argument("--headed", action="store_true", help="Show the browser (live runs)")
    pr.add_argument("--record-dir", default="", help="Directory to record session video (live)")
    pr.add_argument("--artifacts", default="", help="Directory for failure screenshots")
    pr.add_argument("--max-retries", type=int, default=2, help="Max auto-retries per step")
    pr.add_argument("--keep-going", action="store_true", help="Don't stop at the first failure")
    pr.add_argument("--json", action="store_true", help="Emit JSON instead of Markdown")
    pr.add_argument("--report", default="", help="Write the report to this path")
    pr.set_defaults(func=cmd_run)

    sub.add_parser("demo", help="Run a built-in self-healing demo (no browser needed)").set_defaults(func=cmd_demo)
    sub.add_parser("doctor", help="Check whether Playwright is available").set_defaults(func=cmd_doctor)
    sub.add_parser("version", help="Print version").set_defaults(func=cmd_version)
    return p


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    if not getattr(args, "command", None):
        parser.print_help()
        sys.exit(0)
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()
