#!/usr/bin/env bash
# chrome-tab-cleaner installer.
#   ./install.sh            symlink the `chrome-tabs` CLI into ~/.local/bin
#   ./install.sh --help     show agent (Claude / Codex) install instructions
set -euo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
bindir="${HOME}/.local/bin"

usage() {
  cat <<EOF
chrome-tab-cleaner installer

Standalone CLI:
  ./install.sh                 symlink ./bin/chrome-tabs -> ${bindir}/chrome-tabs
  Then: chrome-tabs analyze

Claude Code (plugin):
  /plugin marketplace add ${repo}
  /plugin install chrome-tab-cleaner@chrome-tab-cleaner

Codex CLI (reads the same Claude plugin format):
  codex plugin marketplace add ${repo}
  codex plugin install chrome-tab-cleaner@chrome-tab-cleaner

After installing the plugin, just say "my browser has too many tabs, clean it up"
(auto-triggers the skill) or run /clean-tabs.
EOF
}

case "${1:-}" in
  -h|--help) usage; exit 0 ;;
esac

mkdir -p "$bindir"
ln -sf "${repo}/bin/chrome-tabs" "${bindir}/chrome-tabs"
chmod +x "${repo}/bin/chrome-tabs" "${repo}/plugins/chrome-tab-cleaner/scripts/chrome_tabs.py"
echo "Linked ${bindir}/chrome-tabs"
case ":${PATH}:" in
  *":${bindir}:"*) ;;
  *) echo "note: ${bindir} is not on your PATH; add it to use 'chrome-tabs' directly." ;;
esac
echo
echo "Run './install.sh --help' for Claude Code / Codex plugin install steps."
