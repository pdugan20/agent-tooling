#!/usr/bin/env bash

set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
runtime=codex
if (($#)); then
  if [[ $# == 1 && $1 == --claude ]]; then
    runtime=claude
  else
    echo "Usage: $0 [--claude]" >&2
    exit 2
  fi
fi

claude_config_dir=${CLAUDE_CONFIG_DIR:-"$HOME/.claude"}
codex_home=${CODEX_HOME:-"$HOME/.codex"}
failures=0

pass() {
  echo "PASS $1"
}

fail() {
  echo "FAIL $1" >&2
  failures=$((failures + 1))
}

check_command() {
  local command_name=$1
  local install_hint=$2
  if command -v "$command_name" >/dev/null 2>&1; then
    pass "$command_name is available for Claude's LSP plugin"
  else
    fail "$command_name is missing; $install_hint"
  fi
}

check_link() {
  local source=$1
  local target=$2
  if [[ -L $target && $(readlink "$target") == "$source" ]]; then
    pass "$target"
  else
    fail "$target should link to $source"
  fi
}

check_link "$ROOT/global/reference" "$codex_home/reference"

if [[ $runtime == claude ]]; then
  check_link "$ROOT/global/AGENTS.md" "$claude_config_dir/CLAUDE.md"
  check_command sourcekit-lsp "install Xcode or the Swift toolchain"
  check_command typescript-language-server "run npm install --global typescript typescript-language-server"
  skills_target="$claude_config_dir/skills"
else
  check_link "$ROOT/global/AGENTS.md" "$codex_home/AGENTS.md"
  skills_target="$HOME/.agents/skills"
fi

groups="$codex_home/local/skill-groups"
xcode_options=(--target "$skills_target" --check)
if [[ $runtime == codex ]]; then xcode_options+=(--groups "$groups/sources"); fi

for skill_dir in "$ROOT"/.agents/skills/*; do
  [[ -f $skill_dir/SKILL.md ]] || continue
  name=${skill_dir##*/}
  if [[ $runtime == codex && -L $groups/sources/$name && $(readlink "$groups/sources/$name") == "$skill_dir" ]]; then
    if [[ -e $skills_target/$name || -L $skills_target/$name ]]; then
      fail "$name loads twice, from its skill group and from $skills_target/$name"
    else
      pass "$name loads from a skill group"
    fi
    continue
  fi
  check_link "$skill_dir" "$skills_target/$name"
done

if [[ $runtime == codex && -f $groups/installed.json ]]; then
  script=$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["script"])' "$groups/installed.json")
  if python3 "$script" check; then
    pass "Skill groups are current"
  else
    fail "Skill groups are out of date; rerun bootstrap"
  fi
fi

if ! python3 "$ROOT/scripts/link_xcode_skills.py" "${xcode_options[@]}"; then
  failures=$((failures + 1))
fi

if ! command -v "$runtime" >/dev/null 2>&1; then
  fail "$runtime CLI is not installed"
  exit 1
fi

if [[ $runtime == codex ]]; then
  if python3 - "$codex_home/config.toml" "$ROOT/config/codex-mcp-servers.json" \
    "$ROOT/scripts/configure-codex.py" <<'PY'; then
import importlib.util
import json
import sys
import tomllib
from pathlib import Path

# Compare against the manifest as setup writes it: bare commands pinned to absolute paths.
spec = importlib.util.spec_from_file_location("configure_codex", sys.argv[3])
configure_codex = importlib.util.module_from_spec(spec)
spec.loader.exec_module(configure_codex)

config = tomllib.loads(Path(sys.argv[1]).read_text())
actual = config.get("mcp_servers", {})
expected = configure_codex.resolve_mcp_commands(
    json.loads(Path(sys.argv[2]).read_text()), configured=actual
)
raise SystemExit(0 if all(actual.get(name) == spec for name, spec in expected.items()) else 1)
PY
    pass "Managed Codex MCP servers match the pinned manifest"
  else
    fail "Managed Codex MCP servers drifted; rerun bootstrap"
  fi

  if codex_plugins=$(python3 "$ROOT/scripts/list_codex_plugins.py"); then
    while IFS= read -r plugin; do
      [[ -n $plugin ]] || continue
      if PLUGIN_ID="$plugin" python3 -c '
import json, os, sys
data = json.load(sys.stdin)
target = os.environ["PLUGIN_ID"]
raise SystemExit(0 if any(item.get("pluginId") == target and item.get("enabled") for item in data.get("installed", [])) else 1)
' <<<"$codex_plugins"; then
        pass "Codex plugin $plugin"
      else
        fail "Codex plugin $plugin is not installed and enabled"
      fi
    done <"$ROOT/config/codex-plugins.txt"

    # These load only in a project that lists them, so they should be installed and off.
    while IFS= read -r plugin; do
      [[ -n $plugin ]] || continue
      if PLUGIN_ID="$plugin" python3 -c '
import json, os, sys
data = json.load(sys.stdin)
target = os.environ["PLUGIN_ID"]
raise SystemExit(0 if any(item.get("pluginId") == target and not item.get("enabled") for item in data.get("installed", [])) else 1)
' <<<"$codex_plugins"; then
        pass "Codex plugin $plugin is installed for the projects that list it"
      else
        fail "Codex plugin $plugin should be installed and off by default; rerun setup"
      fi
    done <"$ROOT/config/codex-project-plugins.txt"

    if python3 -c '
import json, sys
data = json.load(sys.stdin)
enabled = [item for item in data.get("installed", []) if item.get("pluginId", "").startswith("superpowers@") and item.get("enabled")]
raise SystemExit(1 if enabled else 0)
' <<<"$codex_plugins"; then
      pass "No Superpowers plugin is enabled in Codex"
    else
      fail "A Superpowers plugin is enabled in Codex; this setup retired it, so disable or remove it"
    fi
  else
    fail "Codex couldn't list its plugins, so none of them were checked"
  fi

  echo "INFO Codex-managed plugin installation is verified in the Plugins tab, not by the CLI:"
  while IFS= read -r plugin; do
    [[ -n $plugin && $plugin != \#* ]] || continue
    echo "INFO   $plugin"
  done <"$ROOT/config/codex-managed-plugins.txt"
fi

if [[ $runtime == claude ]]; then
  claude_plugins=$(claude plugin list --json)
  while IFS= read -r plugin; do
    [[ -n $plugin ]] || continue
    if PLUGIN_ID="$plugin" python3 -c '
import json, os, sys
data = json.load(sys.stdin)
target = os.environ["PLUGIN_ID"]
raise SystemExit(0 if any(item.get("id") == target and item.get("scope") == "user" and item.get("enabled") for item in data) else 1)
' <<<"$claude_plugins"; then
      pass "Claude plugin $plugin"
    else
      fail "Claude plugin $plugin is not installed and enabled at user scope"
    fi
  done <"$ROOT/config/claude-plugins.txt"

  if python3 -c '
import json, sys
data = json.load(sys.stdin)
enabled = [item for item in data if item.get("id", "").startswith("superpowers@") and item.get("scope") == "user" and item.get("enabled")]
raise SystemExit(1 if enabled else 0)
' <<<"$claude_plugins"; then
    pass "No Superpowers plugin is enabled in Claude"
  else
    fail "A Superpowers plugin is enabled in Claude; this setup retired it, so disable or remove it"
  fi

fi

if [[ $runtime == codex ]]; then
  if python3 - "$codex_home" <<'PY'; then
import sys
import tomllib
from pathlib import Path

codex_home = Path(sys.argv[1])
config = tomllib.loads((codex_home / "config.toml").read_text())
disabled = {
    Path(item["path"]).resolve()
    for item in config.get("skills", {}).get("config", [])
    if item.get("enabled") is False
}
root = codex_home / "plugins/cache/openai-curated-remote/product-design"
expected = set()
if root.exists():
    for name in ("ideate", "index"):
        expected.update(path.resolve() for path in root.glob(f"*/skills/{name}/SKILL.md"))
raise SystemExit(0 if expected <= disabled else 1)
PY
    pass "Product Design image ideation skills are disabled"
  else
    fail "Codex skill override policy is incomplete; rerun bootstrap"
  fi

fi

broken=()
link_roots=("$skills_target")
if [[ $runtime == codex ]]; then link_roots+=("$codex_home/skills"); fi
for root in "${link_roots[@]}"; do
  [[ -d $root ]] || continue
  for link in "$root"/*; do
    if [[ -L $link && ! -e $link ]]; then broken+=("$link"); fi
  done
done
if ((${#broken[@]})); then
  fail "Skill links point at nothing: ${broken[*]}"
else
  pass "Every skill link points at a real folder"
fi

if ((failures)); then
  echo "$failures setup check(s) failed." >&2
  exit 1
fi

echo "$runtime setup verified."
