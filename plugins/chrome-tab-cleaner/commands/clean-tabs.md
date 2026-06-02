---
description: Analyze your Chromium browser's tabs and clean up the junk after you confirm (macOS).
---

Run the Chrome tab cleanup workflow.

1. If a `chrome-devtools-mcp` automation browser is running, stop only that
   disposable instance first (it hijacks AppleScript and hides the real tabs):
   ```bash
   pgrep -f "chrome-devtools-mcp/chrome-profile" && pkill -f "user-data-dir=.*chrome-devtools-mcp/chrome-profile"
   ```

2. Analyze the user's real browser and show the category table:
   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT:-${CODEX_PLUGIN_ROOT}}/scripts/chrome_tabs.py" analyze
   ```

3. Ask which tier to close — `junk` (safest), `junk`+`browsing`, or `aggressive`
   (keeps only the work-dashboard allow-list). Preview with a dry-run and, **only
   after the user confirms the number**, re-run with `--execute`:
   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT:-${CODEX_PLUGIN_ROOT}}/scripts/chrome_tabs.py" close --tier junk
   python3 "${CLAUDE_PLUGIN_ROOT:-${CODEX_PLUGIN_ROOT}}/scripts/chrome_tabs.py" close --tier junk --execute
   ```

Optional argument: $ARGUMENTS — if the user named a tier (e.g. "junk" or
"aggressive"), use it as the default suggestion but still confirm before executing.
For a non-Chrome browser, add `--browser "Brave Browser"` (or `Microsoft Edge`,
`Chromium`).

Never run `--execute` without explicit confirmation of the count. Closed tabs are
recoverable with Cmd+Shift+T and browsing history is untouched.
