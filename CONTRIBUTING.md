# Contributing

Thanks for your interest in chrome-tab-cleaner!

## Project layout

```
chrome_tabs.py        the engine (single source of truth)  ── plugins/chrome-tab-cleaner/scripts/
bin/chrome-tabs       standalone launcher that execs the engine
.claude-plugin/       Claude Code marketplace + plugin manifest
.codex-plugin/        Codex plugin manifest (lives inside the plugin dir)
skills/ commands/     agent-facing wrappers; both just call the engine
```

The engine is **agent-agnostic** — it is a plain Python CLI. Claude Code, Codex,
and the standalone `chrome-tabs` command are all thin layers over it. Keep agent
logic out of the engine.

## Development

- Requires macOS + Python 3 (stdlib only) + a Chromium-based browser.
- Always test with the read-only path first:
  ```bash
  python3 plugins/chrome-tab-cleaner/scripts/chrome_tabs.py analyze
  python3 plugins/chrome-tab-cleaner/scripts/chrome_tabs.py close --tier junk   # dry-run
  ```
- `close` is dry-run unless `--execute`. Never commit code that closes tabs
  without an explicit `--execute`.

## Conventions

- No third-party dependencies in the engine.
- New categories go in `classify()` (mind the priority order) with a label in
  `CAT_LABEL` and, if relevant, membership in a tier in `TIERS`.
- Prefer config-file extension points over hardcoding personal hosts.

## Pull requests

Keep PRs focused, update `CHANGELOG.md`, and describe how you tested against a
real browser.
