"""Browser drivers — the thing that actually executes a Step.

Two implementations:

* ``DryRunDriver`` — a dependency-free simulator. It "succeeds" by default and
  can be scripted to fail a given step N times (then succeed), which lets the
  whole troubleshoot-and-retry loop be exercised in tests/CI without a browser.
* ``PlaywrightDriver`` — drives a real Chromium via Playwright (optional
  dependency). It records a video of the session and surfaces the underlying
  error text so the troubleshooter can classify failures.
"""

from __future__ import annotations

from typing import Optional, Protocol

from .plan import ActionType, Step


class StepError(Exception):
    """Raised by a driver when a Step fails. The message is classified."""


class BrowserDriver(Protocol):
    video_path: str

    def start(self) -> None: ...
    def execute(self, step: Step) -> None: ...
    def screenshot(self, path: str) -> str: ...
    def stop(self) -> None: ...


class DryRunDriver:
    """Simulated driver. Scriptable failures make retries testable offline.

    ``fail_script`` maps a step key (its ``label`` or ``action:target``) to a
    ``(error_message, fail_times)`` pair: the step raises ``StepError`` for the
    first ``fail_times`` attempts, then succeeds.
    """

    def __init__(self, fail_script: Optional[dict] = None, video_path: str = "") -> None:
        self.fail_script = fail_script or {}
        self.video_path = video_path
        self._attempts: dict[str, int] = {}
        self.executed: list[str] = []

    def start(self) -> None:
        return None

    def execute(self, step: Step) -> None:
        key = step.key()
        self.executed.append(key)
        spec = self.fail_script.get(step.label) or self.fail_script.get(key)
        if spec:
            message, fail_times = spec
            self._attempts[key] = self._attempts.get(key, 0) + 1
            if self._attempts[key] <= int(fail_times):
                raise StepError(message)
        # otherwise: success (no-op)

    def screenshot(self, path: str) -> str:
        return ""  # nothing to capture in a simulation

    def stop(self) -> None:
        return None


class PlaywrightDriver:
    """Live Chromium driver via Playwright (optional dependency).

    Install with ``pip install 'browser-autopilot[playwright]'`` then
    ``playwright install chromium``.
    """

    def __init__(self, headless: bool = True, record_dir: str = "") -> None:
        self.headless = headless
        self.record_dir = record_dir
        self.video_path = ""
        self._pw = None
        self._browser = None
        self._context = None
        self._page = None

    def start(self) -> None:
        try:
            from playwright.sync_api import sync_playwright
        except Exception as exc:  # pragma: no cover - requires optional dep
            raise StepError(
                "Playwright is not installed. Run: pip install 'browser-autopilot[playwright]' "
                "&& playwright install chromium"
            ) from exc
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(headless=self.headless)
        kwargs = {"record_video_dir": self.record_dir} if self.record_dir else {}
        self._context = self._browser.new_context(**kwargs)
        self._page = self._context.new_page()

    def execute(self, step: Step) -> None:  # pragma: no cover - requires browser
        page = self._page
        try:
            if step.extra_wait_ms:
                page.wait_for_timeout(step.extra_wait_ms)
            if step.action is ActionType.goto:
                page.goto(step.target, timeout=step.timeout_ms,
                          wait_until="networkidle" if step.wait_for_network_idle else "load")
            elif step.action is ActionType.click:
                loc = page.locator(step.target)
                if step.scroll_into_view:
                    loc.scroll_into_view_if_needed(timeout=step.timeout_ms)
                loc.click(timeout=step.timeout_ms)
            elif step.action is ActionType.fill:
                page.locator(step.target).fill(step.value, timeout=step.timeout_ms)
            elif step.action is ActionType.wait_for:
                page.locator(step.target).wait_for(timeout=step.timeout_ms)
            elif step.action is ActionType.assert_text:
                text = page.locator(step.target).inner_text(timeout=step.timeout_ms)
                if step.value not in text:
                    raise StepError(
                        f"assertion failed: expected {step.value!r} in element text "
                        f"(got {text[:60]!r})"
                    )
            elif step.action is ActionType.screenshot:
                page.screenshot(path=step.target or "screenshot.png")
        except StepError:
            raise
        except Exception as exc:  # surface the message for classification
            raise StepError(str(exc)) from exc

    def screenshot(self, path: str) -> str:  # pragma: no cover - requires browser
        try:
            self._page.screenshot(path=path)
            return path
        except Exception:
            return ""

    def stop(self) -> None:  # pragma: no cover - requires browser
        try:
            if self._page is not None and self._page.video is not None:
                self.video_path = self._page.video.path() or ""
        except Exception:
            pass
        for closer in (self._context, self._browser):
            try:
                if closer is not None:
                    closer.close()
            except Exception:
                pass
        try:
            if self._pw is not None:
                self._pw.stop()
        except Exception:
            pass
