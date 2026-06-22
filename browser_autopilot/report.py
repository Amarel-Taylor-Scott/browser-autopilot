"""Render a RunReport as JSON or a human-readable Markdown summary."""

from __future__ import annotations

import json

from .runner import RunReport, StepResult


def to_dict(report: RunReport) -> dict:
    return {
        "title": report.title,
        "success": report.success,
        "healed": report.healed,
        "video_path": report.video_path,
        "artifacts_dir": report.artifacts_dir,
        "steps": [_step_to_dict(s) for s in report.steps],
        "events": report.events,
    }


def _step_to_dict(s: StepResult) -> dict:
    out = {
        "step": s.step.describe(),
        "label": s.step.label,
        "status": s.status,
        "attempts": s.attempts,
    }
    if s.error:
        out["error"] = s.error
    if s.screenshot:
        out["screenshot"] = s.screenshot
    if s.diagnosis is not None:
        d = s.diagnosis
        out["diagnosis"] = {
            "category": d.category.value,
            "summary": d.summary,
            "likely_cause": d.likely_cause,
            "suggestions": list(d.suggestions),
            "retry_note": d.retry.note,
            "auto_retried": d.retry.should_retry,
            "proposal": d.proposal,
        }
    return out


def to_json(report: RunReport, indent: int = 2) -> str:
    return json.dumps(to_dict(report), indent=indent)


def to_markdown(report: RunReport) -> str:
    ok = sum(1 for s in report.steps if s.status == "ok")
    failed = sum(1 for s in report.steps if s.status == "failed")
    status = "✅ PASSED" if report.success else "❌ FAILED"

    out: list[str] = []
    out.append(f"# Browser Autopilot run — {report.title}\n")
    out.append(f"**{status}** · {ok} ok · {failed} failed · {report.healed} self-healed\n")
    if report.video_path:
        out.append(f"- 🎥 video: `{report.video_path}`")
    if report.artifacts_dir:
        out.append(f"- 📁 artifacts: `{report.artifacts_dir}`")
    out.append("")

    out.append("## Steps\n")
    for i, s in enumerate(report.steps):
        icon = "✅" if s.status == "ok" else "❌"
        extra = f" (after {s.attempts} attempts)" if s.attempts > 1 else ""
        out.append(f"{i + 1}. {icon} `{s.step.describe()}`{extra}")
        if s.status == "failed" and s.diagnosis is not None:
            d = s.diagnosis
            out.append(f"   - **{d.category.value}** — {d.summary}")
            out.append(f"   - likely cause: {d.likely_cause}")
            out.append("   - suggestions:")
            for tip in d.suggestions:
                out.append(f"     - {tip}")
            if d.proposal:
                out.append(f"   - 🤖 proposed fix: {d.proposal}")
            if s.screenshot:
                out.append(f"   - 📸 screenshot: `{s.screenshot}`")
    out.append("")
    return "\n".join(out)
