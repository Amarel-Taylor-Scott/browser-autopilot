# Security Policy

`browser-autopilot` drives web browsers from declarative plans. Be mindful:

- **Plans may contain selectors and form values** (including credentials). Don't
  commit secrets into plan files; pass them via your own environment/secret store
  and template them in at runtime.
- Recorded **videos and screenshots can capture sensitive on-screen content** —
  store run artifacts accordingly.
- Only automate sites you are authorized to automate, and respect their terms.

## Reporting

Use [GitHub's private report form](https://github.com/Amarel-Taylor-Scott/browser-autopilot/security/advisories/new) for any security concern rather than opening a
public issue.
