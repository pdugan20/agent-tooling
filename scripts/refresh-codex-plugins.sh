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

marketplaces=$(python3 -c 'import sys; print("\n".join(sorted({line.strip().rsplit("@", 1)[1] for path in sys.argv[1:] for line in open(path) if line.strip() and not line.lstrip().startswith("#")})))' "$ROOT"/config/codex-{plugins,project-plugins}.txt)
while IFS= read -r marketplace; do
  codex plugin marketplace upgrade "$marketplace"
done <<<"$marketplaces"

while IFS= read -r plugin; do
  [[ -n $plugin ]] || continue
  echo "Refreshing $plugin"
  codex plugin add "$plugin"
done < <(cat "$ROOT/config/codex-plugins.txt" "$ROOT/config/codex-project-plugins.txt")

python3 "$ROOT/scripts/configure-codex.py" --config "${CODEX_HOME:-$HOME/.codex}/config.toml" \
  --codex-home "${CODEX_HOME:-$HOME/.codex}" --plugins "$ROOT/config/codex-plugins.txt"

# An up-to-date marketplace can keep its old last_updated timestamp.
python3 - "${CODEX_HOME:-$HOME/.codex}/local/marketplace-checks.json" "$marketplaces" <<'PYTHON'
import json
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

path = Path(sys.argv[1])
path.parent.mkdir(parents=True, exist_ok=True)
checked = dict.fromkeys(sys.argv[2].splitlines(), datetime.now(UTC).isoformat())
with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as handle:
    json.dump(checked, handle)
Path(handle.name).replace(path)
PYTHON

echo "Marketplace-installed Codex plugins refreshed."
echo "Codex-managed plugins update separately through the Plugins tab. Start a new task to load changes."
