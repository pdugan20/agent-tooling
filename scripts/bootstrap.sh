#!/usr/bin/env bash

set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
runtime=codex
cloud=false
extra_skills=()
if (($#)); then
  if [[ $# == 1 && $1 == --claude ]]; then
    runtime=claude
  elif [[ $1 == --cloud ]]; then
    cloud=true
    shift
    # Skill folders from other checkouts in the same environment.
    for folder in "$@"; do
      if [[ ! -f $folder/SKILL.md ]]; then
        echo "Not a skill folder: $folder" >&2
        exit 1
      fi
      extra_skills+=("$(cd "$folder" && pwd)")
    done
  else
    echo "Usage: $0 [--claude | --cloud [skill folder ...]]" >&2
    exit 2
  fi
fi

# A Codex Cloud machine gets the instructions and the portable skills only. Its
# settings, hooks and MCP servers belong to the environment, and the skills in
# this list need a Mac.
excluded=" "
if [[ $cloud == true ]]; then
  while IFS= read -r name || [[ -n $name ]]; do
    [[ -z $name || $name == \#* ]] && continue
    if [[ ! -f "$ROOT/.agents/skills/$name/SKILL.md" ]]; then
      echo "config/cloud-excluded-skills.txt names a skill that isn't here: $name" >&2
      exit 1
    fi
    excluded+="$name "
  done <"$ROOT/config/cloud-excluded-skills.txt"
fi

claude_config_dir=${CLAUDE_CONFIG_DIR:-"$HOME/.claude"}
codex_home=${CODEX_HOME:-"$HOME/.codex"}

link_path() {
  local source=$1
  local target=$2

  mkdir -p "$(dirname "$target")"
  if [[ -L $target && $(readlink "$target") == "$source" ]]; then
    return
  fi
  if [[ -e $target || -L $target ]]; then
    echo "Refusing to replace existing path: $target" >&2
    echo "Compare and preserve it before changing its owner; no path was removed." >&2
    exit 1
  fi
  ln -s "$source" "$target"
}

link_path "$ROOT/global/reference" "$codex_home/reference"

if [[ $runtime == claude ]]; then
  link_path "$ROOT/global/AGENTS.md" "$claude_config_dir/CLAUDE.md"
  for style in "$ROOT"/global/output-styles/*.md; do
    [[ -f $style ]] || continue
    link_path "$style" "$claude_config_dir/output-styles/${style##*/}"
  done
  skills_target="$claude_config_dir/skills"
else
  link_path "$ROOT/global/AGENTS.md" "$codex_home/AGENTS.md"
  skills_target="$HOME/.agents/skills"
fi

# Drop links this script made for skills that are no longer here.
for old_link in "$skills_target"/*; do
  if [[ -L $old_link && ! -e $old_link && $(readlink "$old_link") == "$ROOT/.agents/skills/"* ]]; then
    rm "$old_link"
  fi
done

linked=0
for skill_dir in "$ROOT"/.agents/skills/*; do
  [[ -f $skill_dir/SKILL.md ]] || continue
  if [[ $excluded == *" ${skill_dir##*/} "* ]]; then
    # Drop a link this script made before the skill joined the list.
    old_link="$skills_target/${skill_dir##*/}"
    if [[ -L $old_link && $(readlink "$old_link") == "$skill_dir" ]]; then rm "$old_link"; fi
    continue
  fi
  link_path "$skill_dir" "$skills_target/${skill_dir##*/}"
  linked=$((linked + 1))
done

if [[ $cloud == true ]]; then
  for skill_dir in ${extra_skills[@]+"${extra_skills[@]}"}; do
    link_path "$skill_dir" "$skills_target/${skill_dir##*/}"
    linked=$((linked + 1))
  done
  echo "Codex Cloud setup linked $codex_home/AGENTS.md and $linked skills in $skills_target."
  exit 0
fi

python3 "$ROOT/scripts/link_xcode_skills.py" --target "$skills_target"

if [[ $runtime == claude ]]; then
  python3 "$ROOT/scripts/configure-claude.py" --settings "$claude_config_dir/settings.json"
else
  python3 "$ROOT/scripts/configure-codex.py" \
    --config "$codex_home/config.toml" \
    --codex-home "$codex_home" \
    --mcp-servers "$ROOT/config/codex-mcp-servers.json"
fi

echo "$runtime links and routing settings are configured."
