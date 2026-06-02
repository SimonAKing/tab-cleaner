# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/), and this project adheres to
[Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-06-02

### Added
- Core engine `chrome_tabs.py`: enumerate, classify, and close Chromium-browser
  tabs on macOS via AppleScript (no dependencies).
- Subcommands `analyze`, `list`, and `close` (dry-run by default, `--execute` to apply).
- Tiers `junk`, `browsing`, `aggressive`, plus per-category targeting.
- Multi-browser support via `--browser` (Chrome, Brave, Edge, Chromium).
- JSON config (`~/.config/chrome-tab-cleaner/config.json` or `--config`) to extend
  the work-dashboard / social allow-lists.
- Claude Code plugin (`.claude-plugin`) and Codex plugin (`.codex-plugin`) sharing
  one skill, one command, and one engine.
- Standalone CLI launcher `bin/chrome-tabs` and `install.sh`.
- Guard that refuses to act on / warns about the `chrome-devtools-mcp` automation
  profile hijacking AppleScript.
