"""Automation plan model — a portable, JSON-serializable list of browser steps.

A plan is deliberately simple and declarative so it can be written by hand, by a
script, or by an LLM, and replayed against any driver (live Playwright or the
dry-run simulator).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum


class ActionType(str, Enum):
    goto = "goto"            # target = URL
    click = "click"          # target = selector
    fill = "fill"            # target = selector, value = text
    wait_for = "wait_for"    # target = selector
    assert_text = "assert_text"  # target = selector, value = expected substring
    screenshot = "screenshot"    # target = path (optional)


@dataclass
class Step:
    """A single browser action. Retry-tuning fields are mutated by the runner."""

    action: ActionType
    target: str = ""
    value: str = ""
    timeout_ms: int = 10_000
    label: str = ""
    # tuning knobs the troubleshooter may set when retrying:
    extra_wait_ms: int = 0
    wait_for_network_idle: bool = False
    scroll_into_view: bool = False

    def describe(self) -> str:
        a = self.action.value if isinstance(self.action, ActionType) else str(self.action)
        bits = [a]
        if self.target:
            bits.append(self.target)
        if self.value:
            v = self.value if len(self.value) <= 30 else self.value[:27] + "..."
            bits.append(f"= {v!r}")
        return " ".join(bits)

    def key(self) -> str:
        return self.label or f"{self.action.value}:{self.target}"

    def to_dict(self) -> dict:
        return {
            "action": self.action.value,
            "target": self.target,
            "value": self.value,
            "timeout_ms": self.timeout_ms,
            "label": self.label,
            "extra_wait_ms": self.extra_wait_ms,
            "wait_for_network_idle": self.wait_for_network_idle,
            "scroll_into_view": self.scroll_into_view,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Step":
        return cls(
            action=ActionType(d["action"]),
            target=d.get("target", ""),
            value=d.get("value", ""),
            timeout_ms=int(d.get("timeout_ms", 10_000)),
            label=d.get("label", ""),
            extra_wait_ms=int(d.get("extra_wait_ms", 0)),
            wait_for_network_idle=bool(d.get("wait_for_network_idle", False)),
            scroll_into_view=bool(d.get("scroll_into_view", False)),
        )


@dataclass
class Plan:
    title: str
    steps: list[Step] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"title": self.title, "steps": [s.to_dict() for s in self.steps]}

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent)

    @classmethod
    def from_dict(cls, d: dict) -> "Plan":
        return cls(title=d.get("title", "untitled"),
                   steps=[Step.from_dict(s) for s in d.get("steps", [])])

    @classmethod
    def from_json(cls, text: str) -> "Plan":
        return cls.from_dict(json.loads(text))
