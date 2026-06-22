"""The self-troubleshooting engine.

Given a failed step and the error text, classify the failure, explain the likely
cause, suggest concrete fixes, and derive a retry strategy. Classification is
deterministic (keyword heuristics) so it runs anywhere with no dependencies — but
an optional ``propose_fix`` hook lets an LLM add richer, context-aware advice.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import Enum

from .plan import Step


class FailureCategory(str, Enum):
    selector_not_found = "selector_not_found"
    timeout = "timeout"
    navigation = "navigation"
    detached = "detached"
    not_visible = "not_visible"
    assertion = "assertion"
    blocked = "blocked"
    unknown = "unknown"


@dataclass(frozen=True)
class RetryStrategy:
    should_retry: bool = False
    timeout_ms: int | None = None        # override the step timeout on retry
    extra_wait_ms: int = 0
    wait_for_network_idle: bool = False
    scroll_into_view: bool = False
    requery: bool = False
    try_alt_selectors: bool = False
    backoff_ms: int = 0
    max_retries: int = 2
    note: str = ""


@dataclass(frozen=True)
class Diagnosis:
    category: FailureCategory
    summary: str
    likely_cause: str
    suggestions: tuple[str, ...]
    retry: RetryStrategy
    proposal: str = ""  # optional LLM-provided advice


# --- classification -------------------------------------------------------

# Ordered (first match wins). More specific signals come first.
_RULES: list[tuple[FailureCategory, tuple[str, ...]]] = [
    (FailureCategory.assertion, ("assertion failed", "expected", "to contain")),
    (FailureCategory.blocked, ("captcha", "access denied", "403", "forbidden",
                               "are you a robot", "bot detection", "cloudflare",
                               "login required", "sign in to continue")),
    (FailureCategory.detached, ("detached", "not attached", "stale", "node is detached")),
    (FailureCategory.not_visible, ("not visible", "intercepts pointer", "outside of the viewport",
                                   "not clickable", "element is obscured", "hidden")),
    (FailureCategory.selector_not_found, ("waiting for selector", "no element", "no node found",
                                          "selector resolved to", "locator.", "not found",
                                          "failed to find element")),
    (FailureCategory.timeout, ("timeout", "timed out", "exceeded")),
    (FailureCategory.navigation, ("net::", "err_", "navigation", "dns", "connection refused",
                                  "page crashed", "name_not_resolved", "connection closed")),
]


def classify(error_text: str) -> FailureCategory:
    low = (error_text or "").lower()
    for category, needles in _RULES:
        if any(n in low for n in needles):
            return category
    return FailureCategory.unknown


# --- diagnosis ------------------------------------------------------------

def _strategy_for(category: FailureCategory, step: Step) -> RetryStrategy:
    t = step.timeout_ms
    if category is FailureCategory.selector_not_found:
        return RetryStrategy(should_retry=True, timeout_ms=min(t * 2, 60_000),
                             wait_for_network_idle=True, extra_wait_ms=1_500,
                             try_alt_selectors=True, max_retries=2,
                             note="wait for network idle, give the element time, try a sturdier selector")
    if category is FailureCategory.timeout:
        return RetryStrategy(should_retry=True, timeout_ms=min(t * 2, 60_000),
                             wait_for_network_idle=True, max_retries=2,
                             note="double the timeout and wait for the page to settle")
    if category is FailureCategory.not_visible:
        return RetryStrategy(should_retry=True, scroll_into_view=True, extra_wait_ms=1_000,
                             max_retries=2, note="scroll into view and wait for overlays/animations")
    if category is FailureCategory.detached:
        return RetryStrategy(should_retry=True, requery=True, extra_wait_ms=500,
                             max_retries=2, note="re-query the element and act in a single step")
    if category is FailureCategory.navigation:
        return RetryStrategy(should_retry=True, backoff_ms=3_000, max_retries=2,
                             note="retry with backoff; verify the host and handle redirects")
    if category is FailureCategory.unknown:
        return RetryStrategy(should_retry=True, backoff_ms=1_000, max_retries=1,
                             note="one cautious retry; inspect the screenshot and logs")
    # assertion / blocked -> do not auto-retry (needs a human / logic change)
    return RetryStrategy(should_retry=False, max_retries=0,
                         note="not auto-retried: needs a fix in the plan, data, or credentials")


_TEXT: dict[FailureCategory, tuple[str, str, tuple[str, ...]]] = {
    FailureCategory.selector_not_found: (
        "The target element was never found.",
        "The selector doesn't match the live DOM, or the element hadn't rendered yet.",
        ("Verify the selector against the live page",
         "Wait for the element/network before acting",
         "Prefer robust selectors: role, text, or data-testid"),
    ),
    FailureCategory.timeout: (
        "The step exceeded its time budget.",
        "The page was slow, still loading, or the awaited condition never became true.",
        ("Increase the step timeout",
         "Wait for 'networkidle' or a specific element",
         "Confirm the page actually reaches the expected state"),
    ),
    FailureCategory.not_visible: (
        "The element exists but couldn't be interacted with.",
        "It was off-screen, covered by an overlay, or mid-animation.",
        ("Scroll the element into view",
         "Dismiss cookie/consent overlays first",
         "Wait for transitions to finish"),
    ),
    FailureCategory.detached: (
        "The element handle went stale.",
        "The DOM re-rendered between locating and acting on the element.",
        ("Re-query the element immediately before acting",
         "Avoid storing element handles across navigations",
         "Use auto-waiting locators rather than raw handles"),
    ),
    FailureCategory.navigation: (
        "Navigation or the network failed.",
        "Bad/unreachable URL, DNS failure, a redirect, or a crashed page.",
        ("Check the URL/host and connectivity",
         "Retry with backoff",
         "Handle redirects and interstitial pages"),
    ),
    FailureCategory.assertion: (
        "An assertion about the page did not hold.",
        "The page content differs from what the plan expected.",
        ("Confirm the expected text/state is correct",
         "Capture a screenshot to inspect the real page",
         "Update the assertion or the upstream steps"),
    ),
    FailureCategory.blocked: (
        "The site appears to be blocking automation.",
        "A login wall, CAPTCHA, or bot-protection is in the way.",
        ("Provide an authenticated session / credentials",
         "Slow down and behave more like a human",
         "Use a real browser profile or an unblock service"),
    ),
    FailureCategory.unknown: (
        "The failure couldn't be classified.",
        "An unrecognized error was raised by the driver.",
        ("Inspect the captured screenshot and event log",
         "Reproduce the step manually",
         "Add the error signature to the troubleshooter"),
    ),
}


def diagnose(step: Step, error_text: str, attempt: int = 1) -> Diagnosis:
    category = classify(error_text)
    summary, cause, suggestions = _TEXT[category]
    return Diagnosis(
        category=category,
        summary=summary,
        likely_cause=cause,
        suggestions=suggestions,
        retry=_strategy_for(category, step),
    )


def apply_strategy(step: Step, strategy: RetryStrategy) -> Step:
    """Return a tuned copy of ``step`` for the next attempt."""
    return replace(
        step,
        timeout_ms=strategy.timeout_ms or step.timeout_ms,
        extra_wait_ms=max(step.extra_wait_ms, strategy.extra_wait_ms, strategy.backoff_ms),
        wait_for_network_idle=step.wait_for_network_idle or strategy.wait_for_network_idle,
        scroll_into_view=step.scroll_into_view or strategy.scroll_into_view,
    )
