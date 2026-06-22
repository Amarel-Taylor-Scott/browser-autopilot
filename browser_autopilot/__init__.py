"""browser-autopilot — LLM browser automation with self-troubleshooting & recording.

Public API:

    from browser_autopilot import Plan, Step, ActionType, run
    from browser_autopilot import DryRunDriver, PlaywrightDriver
    from browser_autopilot import diagnose, classify
"""

from __future__ import annotations

from .__version__ import __version__
from .drivers import DryRunDriver, PlaywrightDriver, StepError
from .plan import ActionType, Plan, Step
from .report import to_json, to_markdown
from .runner import RunReport, StepResult, run
from .troubleshoot import Diagnosis, FailureCategory, RetryStrategy, classify, diagnose

__all__ = [
    "__version__",
    "ActionType", "Plan", "Step",
    "DryRunDriver", "PlaywrightDriver", "StepError",
    "run", "RunReport", "StepResult",
    "diagnose", "classify", "Diagnosis", "FailureCategory", "RetryStrategy",
    "to_json", "to_markdown",
]
