#!/usr/bin/env python3
"""chrome-tab-cleaner — analyze and clean up Chromium-browser tabs on macOS.

Agent-agnostic core engine. Talks to a real, running Chromium-based browser
(Google Chrome / Brave / Microsoft Edge / Chromium) via AppleScript (`osascript`),
enumerates every tab, classifies each into a category, and closes selected
categories — only when asked with `--execute`.

Subcommands:
  analyze            Print a category breakdown (+ a few sample URLs).
  list               Dump every tab as JSON: {window, index, url, host, category}.
  close --tier T     Close tabs in tier/category T. Dry-run unless --execute.

Tiers:
  junk        blank new-tab pages, search-result pages, translate pages, and
              exact-duplicate URLs (first occurrence kept). Zero-risk.
  browsing    social/feed tabs: X/Twitter, Product Hunt, WeChat articles,
              YouTube/Reddit/Discord/Xiaohongshu/TikTok/Instagram, plus surplus
              localhost dev-server tabs.
  aggressive  everything EXCEPT the work-dashboard allow-list. Also closes
              GitHub and misc tabs — use with care.

Closing is reversible in the browser with Cmd+Shift+T and never touches history.

Customize via a JSON config (default ~/.config/chrome-tab-cleaner/config.json or
--config PATH): keys `browser`, `work_hosts`, `work_host_suffixes`,
`social_hosts` extend the built-in defaults.
"""

import argparse
import collections
import json
import os
import subprocess
import sys
import urllib.parse

# chrome-devtools-mcp launches a throwaway Chrome under this profile and can
# hijack AppleScript Apple Events. Never clean it; warn if it is around.
MCP_PROFILE_HINT = "chrome-devtools-mcp/chrome-profile"

DEFAULT_BROWSER = "Google Chrome"

# Widely-recognized developer / cloud dashboards, kept even in aggressive mode.
# These are deliberately generic defaults — add your own (incl. regional or
# company-internal) hosts via the config file, not here. See config.example.json.
WORK_HOSTS = {
    # deploy / hosting
    "vercel.com", "netlify.com", "render.com", "railway.app", "fly.io",
    # cloud consoles
    "console.cloud.google.com", "console.aws.amazon.com", "portal.azure.com",
    "dash.cloudflare.com", "cloudflare.com",
    # data / backend
    "supabase.com", "planetscale.com", "console.upstash.com",
    # observability
    "sentry.io", "posthog.com",
    # app stores
    "appstoreconnect.apple.com", "developer.apple.com", "play.google.com",
    # AI platforms
    "platform.openai.com", "console.anthropic.com", "platform.claude.com",
    "claude.ai", "openrouter.ai",
}
WORK_HOST_SUFFIXES = {".sentry.io"}

# Globally-recognized social / feed sites. Add regional ones via config.
SOCIAL_HOSTS = {
    "youtube.com", "studio.youtube.com", "reddit.com", "discord.com",
    "tiktok.com", "instagram.com", "threads.com", "facebook.com",
    "twitch.tv", "news.ycombinator.com",
}

# Hosts that serve search-result pages (host -> path prefix that means "a search").
SEARCH_ENGINES = {
    "google.com": "/search", "bing.com": "/search", "duckduckgo.com": "/",
    "search.brave.com": "/search", "baidu.com": "/s",
}

CAT_LABEL = {
    "blank": "Blank new-tab pages", "search": "Search-result pages",
    "translate": "Translate pages", "duplicate": "Exact-duplicate URLs",
    "x": "X / Twitter", "producthunt": "Product Hunt",
    "wechat": "WeChat articles", "social": "Social / video / forums",
    "localhost": "Localhost dev servers", "github": "GitHub",
    "work": "Work dashboards (kept)", "other": "Other / docs / tools",
}

TIERS = {
    "junk": {"blank", "search", "translate", "duplicate"},
    "browsing": {"x", "producthunt", "wechat", "social", "localhost"},
}
AGGRESSIVE_KEEP = {"work"}  # everything else is fair game in aggressive mode.

DEFAULT_CONFIG_PATH = os.path.expanduser("~/.config/chrome-tab-cleaner/config.json")


# --------------------------------------------------------------------------- #
# config

def load_config(path):
    p = path or DEFAULT_CONFIG_PATH
    if not os.path.isfile(p):
        return {}
    try:
        with open(p, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError) as e:
        print(f"warning: ignoring bad config {p}: {e}", file=sys.stderr)
        return {}


def apply_config(cfg):
    for host in cfg.get("work_hosts", []):
        WORK_HOSTS.add(host)
    for suf in cfg.get("work_host_suffixes", []):
        WORK_HOST_SUFFIXES.add(suf)
    for host in cfg.get("social_hosts", []):
        SOCIAL_HOSTS.add(host)


# --------------------------------------------------------------------------- #
# AppleScript bridge

def run_osascript(script):
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or "osascript failed")
    return r.stdout


def automation_chrome_running():
    return subprocess.run(["pgrep", "-f", MCP_PROFILE_HINT],
                          capture_output=True).returncode == 0


def get_tabs(browser):
    """Return [{wid, idx, url}], one per tab. Field sep = ASCII 0x1F (Unit
    Separator) — URLs never contain it, and it sidesteps AppleScript's `tab`
    keyword (which can stringify to the literal word "tab")."""
    script = f'''
    set sep to (ASCII character 31)
    set AppleScript's text item delimiters to linefeed
    tell application "{browser}"
      set rows to {{}}
      repeat with w in windows
        set wid to id of w
        set i to 0
        repeat with t in tabs of w
          set i to i + 1
          set end of rows to ((wid as text) & sep & (i as text) & sep & (URL of t))
        end repeat
      end repeat
      return rows as text
    end tell
    '''
    out = run_osascript(script)
    tabs = []
    for line in out.split("\n"):
        if not line.strip():
            continue
        parts = line.split("\x1f", 2)
        if len(parts) == 3:
            tabs.append({"wid": parts[0], "idx": int(parts[1]), "url": parts[2]})
    return tabs


# --------------------------------------------------------------------------- #
# classification

def real_url(u):
    """Unwrap the original URL from a tab-suspender extension wrapper."""
    if u.startswith("chrome-extension://"):
        i = u.rfind("uri=")
        if i != -1:
            return urllib.parse.unquote(u[i + 4:])
    return u


def host_of(u):
    try:
        return urllib.parse.urlparse(u).netloc.replace("www.", "")
    except ValueError:
        return ""


def is_work(host):
    return host in WORK_HOSTS or any(host.endswith(s) for s in WORK_HOST_SUFFIXES)


def classify(tabs):
    """Annotate each tab with real, host, cat. Priority order matters."""
    seen = set()
    for t in tabs:
        r = real_url(t["url"])
        host = host_of(r)
        path = urllib.parse.urlparse(r).path if r else ""
        t["real"], t["host"] = r, host

        if r in ("chrome://newtab/", "about:blank", "") or host.startswith("newtab"):
            cat = "blank"
        elif host in SEARCH_ENGINES and path.startswith(SEARCH_ENGINES[host]) \
                and ("?q=" in r or "?" in r or path != "/"):
            cat = "search"
        elif host.startswith("translate."):
            cat = "translate"
        elif r in seen:
            cat = "duplicate"
        elif host == "x.com":
            cat = "x"
        elif host == "producthunt.com":
            cat = "producthunt"
        elif host == "mp.weixin.qq.com":
            cat = "wechat"
        elif host in SOCIAL_HOSTS:
            cat = "social"
        elif host.startswith("localhost"):
            cat = "localhost"
        elif host == "github.com":
            cat = "github"
        elif is_work(host):
            cat = "work"
        else:
            cat = "other"

        seen.add(r)
        t["cat"] = cat
    return tabs


def cats_for_tiers(tier_args, present_cats):
    cats = set()
    for tier in tier_args:
        for part in (p.strip() for p in tier.split(",")):
            if not part:
                continue
            if part == "aggressive":
                cats |= (present_cats - AGGRESSIVE_KEEP)
            elif part in TIERS:
                cats |= TIERS[part]
            elif part in CAT_LABEL:
                cats.add(part)
            else:
                print(f"unknown tier/category: {part}", file=sys.stderr)
    return cats


# --------------------------------------------------------------------------- #
# commands

ORDER = ["blank", "search", "translate", "duplicate", "x", "producthunt",
         "wechat", "social", "localhost", "github", "other", "work"]


def warn_if_automation():
    if automation_chrome_running():
        print("warning: a chrome-devtools-mcp automation browser is running and may "
              "hijack AppleScript, hiding your real tabs. If counts look wrong, stop it:\n"
              '  pkill -f "user-data-dir=.*chrome-devtools-mcp/chrome-profile"\n',
              file=sys.stderr)


def cmd_analyze(args):
    warn_if_automation()
    tabs = classify(get_tabs(args.browser))
    counts = collections.Counter(t["cat"] for t in tabs)
    samples = collections.defaultdict(list)
    for t in tabs:
        if len(samples[t["cat"]]) < 5:
            samples[t["cat"]].append(t["real"][:100])

    if args.json:
        print(json.dumps({"total": len(tabs), "counts": dict(counts),
                          "samples": dict(samples)}, ensure_ascii=False, indent=2))
        return

    print(f"Total tabs: {len(tabs)}\n")
    print(f"{'count':>6}  category")
    print("-" * 44)
    for cat in ORDER:
        if counts.get(cat):
            print(f"{counts[cat]:>6}  {CAT_LABEL[cat]}")
    junk = sum(counts.get(c, 0) for c in TIERS["junk"])
    browsing = junk + sum(counts.get(c, 0) for c in TIERS["browsing"])
    print("-" * 44)
    print(f"suggested: junk={junk}  junk+browsing={browsing}  "
          f"kept(work)={counts.get('work', 0)}")


def cmd_list(args):
    tabs = classify(get_tabs(args.browser))
    print(json.dumps([{"window": t["wid"], "index": t["idx"], "url": t["real"],
                       "host": t["host"], "category": t["cat"]} for t in tabs],
                     ensure_ascii=False, indent=2))


def cmd_close(args):
    warn_if_automation()
    tabs = classify(get_tabs(args.browser))
    present = {t["cat"] for t in tabs}
    cats = cats_for_tiers(args.tier, present)
    if not cats:
        print("no categories selected; nothing to do.", file=sys.stderr)
        sys.exit(1)

    targets = [t for t in tabs if t["cat"] in cats]
    by_cat = collections.Counter(t["cat"] for t in targets)
    print(f"Will close {len(targets)} of {len(tabs)} tabs:")
    for cat, n in by_cat.most_common():
        print(f"  {n:>6}  {CAT_LABEL.get(cat, cat)}")

    if not args.execute:
        print("\n(dry-run — nothing closed. Add --execute to apply.)")
        return

    # Close highest index first per window so indices don't shift mid-loop.
    per_window = collections.defaultdict(list)
    for t in targets:
        per_window[t["wid"]].append(t["idx"])
    closed = 0
    for wid, idxs in per_window.items():
        for idx in sorted(idxs, reverse=True):
            try:
                run_osascript(f'tell application "{args.browser}" to '
                              f'close tab {idx} of (window id {wid})')
                closed += 1
            except RuntimeError as e:
                print(f"failed to close window {wid} tab {idx}: {e}", file=sys.stderr)
    print(f"\nClosed {closed} tabs. Recover any with Cmd+Shift+T; history is intact.")


def main():
    p = argparse.ArgumentParser(prog="chrome-tabs",
                                description="Analyze and clean up Chromium-browser tabs (macOS).")
    p.add_argument("-b", "--browser", default=None,
                   help=f'Browser app name (default "{DEFAULT_BROWSER}"; also Brave Browser, '
                        'Microsoft Edge, Chromium). Overrides config.')
    p.add_argument("--config", default=None,
                   help=f"Config JSON path (default {DEFAULT_CONFIG_PATH}).")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("analyze", help="Category breakdown of all open tabs.")
    a.add_argument("--json", action="store_true", help="Emit JSON instead of a table.")
    a.set_defaults(func=cmd_analyze)

    sub.add_parser("list", help="Dump every tab as JSON.").set_defaults(func=cmd_list)

    c = sub.add_parser("close", help="Close tabs in the given tier(s).")
    c.add_argument("--tier", action="append", default=[],
                   help="junk | browsing | aggressive | <category>. Repeatable / comma-separated.")
    c.add_argument("--execute", action="store_true", help="Actually close (default dry-run).")
    c.set_defaults(func=cmd_close)

    args = p.parse_args()
    cfg = load_config(args.config)
    apply_config(cfg)
    if args.browser is None:
        args.browser = cfg.get("browser", DEFAULT_BROWSER)
    args.func(args)


if __name__ == "__main__":
    main()
