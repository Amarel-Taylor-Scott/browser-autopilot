# Attribution and Prior Art

`browser-autopilot` is an MIT-licensed Python package maintained by Taylor Scott Amarel (`@Amarel-Taylor-Scott`).

## Upstream Tools and Design Lineage

- **Microsoft Playwright (`[playwright]` optional extra)**: Optional browser automation driver used for live Chromium execution, full-session video capture, and per-failure screenshots; core planning, classification, retry diagnosis, and dry-run testing use Python stdlib only.
- **Declarative E2E Self-Healing and Deterministic Fault Triage**: Applies explicit fault-taxonomy classification (`classify()` -> `FailureCategory` -> `RetryStrategy`) so flaky waits recover cleanly while assertions and bot-block gates fail closed rather than silently bypassing protections.

## Ecosystem Links

- Local Multi-Silo Org Brain generator (`v0.8.0`): [org-brain-generator](https://github.com/Amarel-Taylor-Scott/org-brain-generator)
- Free Teleion Labs Multi-Silo Org Brain and 0-100 Org Grader: [teleionlabs.com](https://teleionlabs.com/) | [app.teleionlabs.com/grader](https://app.teleionlabs.com/grader)

## License

MIT License. See [LICENSE](LICENSE).
