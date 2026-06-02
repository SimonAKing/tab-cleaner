# chrome-tab-cleaner

Analyze and clean up your **Chromium browser's tabs** on macOS — from a Claude
Code / Codex agent, or straight from the terminal.

It enumerates every tab in your *real* browser (Chrome, Brave, Edge, Chromium),
classifies each one, and closes the categories you pick — **only after you
confirm the count**. Closed tabs are recoverable with `Cmd+Shift+T`, and browsing
history is never touched.

> Built after finding **1,837 tabs** in a single window. It happens.

## Why

One Python file (`chrome_tabs.py`, stdlib only) is the whole engine. Everything
else is a thin adapter:

```
                ┌─────────────── chrome_tabs.py (engine) ───────────────┐
   Claude Code ─┤  AppleScript → enumerate → classify → close (confirm) ├─ Codex
                └───────────────────────────┬───────────────────────────┘
                                    bin/chrome-tabs (CLI)
```

Agent-agnostic core, one skill + one command shared by both agents, plus a
standalone CLI. No daemon, no extension, no dependencies.

## What it does

`analyze` gives a category breakdown of every open tab:

```
Total tabs: 1844

 count  category
--------------------------------------------
   117  Blank new-tab pages
   179  Search-result pages
    17  Translate pages
   336  Exact-duplicate URLs
    93  X / Twitter
   124  Product Hunt
    46  WeChat articles
    71  Social / video / forums
    55  Localhost dev servers
   199  GitHub
   485  Other / docs / tools
   122  Work dashboards (kept)
--------------------------------------------
suggested: junk=649  junk+browsing=1038  kept(work)=122
```

`close` removes tabs by **tier**:

| Tier | Closes | Risk |
| --- | --- | --- |
| `junk` | blank pages, search residue, translate pages, exact duplicates | none |
| `browsing` | + X, Product Hunt, WeChat, social/video, surplus localhost | low |
| `aggressive` | everything **except** your work-dashboard allow-list | review first |

Closing is **dry-run by default**; add `--execute` to apply.

## Install

The primary way to use this is as an **agent plugin** — install it once, then
just talk to your agent (see [Usage](#usage)).

### Claude Code

```
/plugin marketplace add SimonAKing/tab-cleaner
/plugin install chrome-tab-cleaner@chrome-tab-cleaner
```

### Codex CLI

Codex reads the same plugin format:

```
codex plugin marketplace add SimonAKing/tab-cleaner
codex plugin install chrome-tab-cleaner@chrome-tab-cleaner
```

Once installed in either agent, just say *"my browser has too many tabs, clean it
up"* (auto-triggers the skill) or run `/clean-tabs`.

> Prefer a local checkout? Clone the repo and use its path instead of the
> `SimonAKing/tab-cleaner` shorthand, e.g. `/plugin marketplace add ~/code/tab-cleaner`.

### Standalone CLI (optional)

If you also want to drive it from the terminal without an agent:

```bash
git clone https://github.com/SimonAKing/tab-cleaner
cd tab-cleaner
./install.sh                 # symlinks `chrome-tabs` into ~/.local/bin
chrome-tabs analyze
```

## Usage

You don't memorize flags — **you just talk to your agent.** Once the plugin is
installed in Claude Code or Codex, say what you want in plain language. The agent
analyzes your tabs, shows you a breakdown, and closes anything **only after you
confirm**:

> "My Chrome has way too many tabs — clean it up"
>
> "Close the junk tabs"
>
> "Just close the duplicates and blank new-tab pages"
>
> "Close everything except my work dashboards"
>
> "Give me a breakdown of what's open right now"

Or run the slash command `/clean-tabs`.

That's the intended experience. The agent decides which engine commands to run,
always previews the count, and asks before closing.

### CLI (advanced / scripting / no agent)

Under the hood it's a plain, dependency-free CLI you can also drive directly —
handy for scripts or if you don't use an agent:

```bash
chrome-tabs analyze                          # breakdown table
chrome-tabs analyze --json                   # machine-readable
chrome-tabs list                             # every tab as JSON
chrome-tabs close --tier junk                # preview (dry-run)
chrome-tabs close --tier junk --execute      # apply
chrome-tabs close --tier junk --tier browsing --execute
chrome-tabs close --tier aggressive          # preview the big sweep
chrome-tabs --browser "Brave Browser" analyze
```

## Configure

The shipped allow-lists are intentionally **generic** (mainstream dev dashboards
and global social sites). Your personal, company-internal, or regional hosts
belong in **your own** config — not in the code — so the engine stays neutral and
your setup stays private.

Copy [`config.example.json`](config.example.json) to
`~/.config/chrome-tab-cleaner/config.json` and edit. Each list **extends** the
built-in defaults:

```json
{
  "browser": "Google Chrome",
  "work_hosts": ["grafana.mycorp.com", "jira.mycorp.com", "linear.app"],
  "work_host_suffixes": [".mycorp.internal"],
  "social_hosts": ["mastodon.social", "bsky.app", "xiaohongshu.com"]
}
```

## How it works

- Talks to the browser through macOS `osascript` (AppleScript). Any Chromium app
  exposes the same scripting dictionary, so `--browser` covers Chrome/Brave/Edge/
  Chromium.
- Decodes URLs wrapped by tab-suspender extensions before classifying.
- Closes highest tab index first per window so indices don't shift mid-sweep.
- Detects the `chrome-devtools-mcp` automation browser (which can hijack
  AppleScript) and warns you to stop that disposable instance first.

## Caveats

- **macOS only** (AppleScript). Arc is not supported (different scripting model).
- You may get a one-time macOS Automation permission prompt for your terminal/agent.

## License

[MIT](LICENSE) © SimonAKing
