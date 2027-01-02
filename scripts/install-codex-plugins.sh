#!/usr/bin/env bash

set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)

if ! command -v codex >/dev/null 2>&1; then
  echo "Codex CLI is not installed." >&2
  exit 1
fi

ensure_marketplace() {
  local name=$1
  local source=$2
  if ! codex plugin marketplace list | awk -v target="$name" '$1 == target { found = 1 } END { exit !found }'; then
    codex plugin marketplace add "$source"
  fi
}

ensure_marketplace firebase https://github.com/firebase/skills.git
ensure_marketplace cloudflare https://github.com/cloudflare/skills.git
ensure_marketplace claude-plugins-official https://github.com/anthropics/claude-plugins-official.git
ensure_marketplace mintlify-marketplace https://github.com/mintlify/mintlify-claude-plugin.git

installed_plugins=$(python3 "$ROOT/scripts/list_codex_plugins.py")
while IFS= read -r plugin; do
  [[ -n $plugin ]] || continue
  if PLUGIN_ID="$plugin" python3 -c 'import json, os, sys; data=json.load(sys.stdin); target=os.environ["PLUGIN_ID"]; raise SystemExit(0 if any(item.get("pluginId") == target for item in data.get("installed", [])) else 1)' <<<"$installed_plugins"; then
    continue
  fi
  codex plugin add "$plugin"
done < <(cat "$ROOT/config/codex-plugins.txt" "$ROOT/config/codex-project-plugins.txt")

# Installing a plugin turns it on in a way a project can't turn off. Plugins in
# codex-project-plugins.txt go back to off, so they load only where a project lists them.
python3 "$ROOT/scripts/configure-codex.py" --config "${CODEX_HOME:-$HOME/.codex}/config.toml" \
  --codex-home "${CODEX_HOME:-$HOME/.codex}" --plugins "$ROOT/config/codex-plugins.txt"

echo "Marketplace-installed Codex plugin set is installed."
echo "Verify config/codex-managed-plugins.txt in the Codex Plugins tab and complete any connector authentication there."
