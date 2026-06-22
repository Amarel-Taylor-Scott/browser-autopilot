# Changelog

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and this project adheres to [Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-06-22

### Added
- Declarative JSON **plan** model (goto/click/fill/wait_for/assert_text/screenshot).
- **Self-troubleshooting engine**: deterministic failure classification
  (timeout, selector-not-found, not-visible, detached, navigation, assertion,
  blocked, unknown) with likely cause, suggestions, and a tailored retry strategy.
- **Runner** that records an event timeline, captures failure screenshots,
  auto-heals retry-worthy steps, and leaves logic/auth failures alone.
- **Drivers**: dependency-free `DryRunDriver` (scriptable failures) and a live
  `PlaywrightDriver` (optional extra) that records session video.
- **Reports** in Markdown and JSON; optional `propose_fix` hook for LLM-augmented advice.
- `browser-autopilot` CLI: `run`, `demo`, `doctor`, `version`.
- Full offline test suite + CI (no browser required).
