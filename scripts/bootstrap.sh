#!/usr/bin/env bash

set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
runtime=codex
cloud=false
add_only=false
extra_skills=()
if (($#)); then
  if [[ $# == 1 && $1 == --claude ]]; then
    runtime=claude
  elif [[ $1 == --cloud ]]; then
    cloud=true
    shift
    if [[ ${1:-} == --add-only ]]; then
      add_only=true
      shift
    fi
    # Skill folders from other checkouts in the same environment.
    for folder in "$@"; do
      if [[ ! -f $folder/SKILL.md ]]; then
        echo "Not a skill folder: $folder" >&2
        exit 1
      fi
      extra_skills+=("$(cd "$folder" && pwd)")
    done
  else
    echo "Usage: $0 [--claude | --cloud [--add-only] [skill folder ...]]" >&2
    exit 2
  fi
fi

# A Codex Cloud machine gets instructions, the SSH helper and everyday skills. Its
# settings, hooks and MCP servers belong to the environment, and a project
# commits any other skills it needs.
everyday=" "
if [[ $cloud == true ]]; then
  while IFS= read -r name || [[ -n $name ]]; do
    [[ -z $name || $name == \#* ]] && continue
    if [[ ! -f "$ROOT/.agents/skills/$name/SKILL.md" ]]; then
      echo "config/cloud-skills.txt names a skill that isn't here: $name" >&2
      exit 1
    fi
    everyday+="$name "
  done <"$ROOT/config/cloud-skills.txt"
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
  if [[ $add_only == true ]]; then break; fi
  if [[ -L $old_link && ! -e $old_link && $(readlink "$old_link") == "$ROOT/.agents/skills/"* ]]; then
    rm "$old_link"
  fi
done

# Codex can load skills as plugin groups that a project turns off, installed by a private script that
# keeps a link to each source here. A second link in the skills folder would load them everywhere.
groups="$codex_home/local/skill-groups"
in_group() {
  [[ $runtime == codex && $cloud == false && -L $groups/sources/$1 && $(readlink "$groups/sources/$1") == "$2" ]]
}

linked=0
grouped=0
for skill_dir in "$ROOT"/.agents/skills/*; do
  [[ -f $skill_dir/SKILL.md ]] || continue
  if [[ $cloud == true && $everyday != *" ${skill_dir##*/} "* ]]; then
    if [[ $add_only == true ]]; then continue; fi
    # Drop a link this script made before the skill left the list.
    old_link="$skills_target/${skill_dir##*/}"
    if [[ -L $old_link && $(readlink "$old_link") == "$skill_dir" ]]; then rm "$old_link"; fi
    continue
  fi
  if in_group "${skill_dir##*/}" "$skill_dir"; then
    old_link="$skills_target/${skill_dir##*/}"
    if [[ -L $old_link && $(readlink "$old_link") == "$skill_dir" ]]; then rm "$old_link"; fi
    grouped=$((grouped + 1))
    continue
  fi
  link_path "$skill_dir" "$skills_target/${skill_dir##*/}"
  linked=$((linked + 1))
done

if [[ $cloud == true ]]; then
  link_path "$ROOT/scripts/mini_ssh.py" "$HOME/.local/bin/mini-ssh"
  for skill_dir in ${extra_skills[@]+"${extra_skills[@]}"}; do
    link_path "$skill_dir" "$skills_target/${skill_dir##*/}"
    linked=$((linked + 1))
  done
  echo "Codex Cloud setup linked $codex_home/AGENTS.md and $linked skills in $skills_target."
  # Only on a real Cloud machine, so the tests download nothing.
  if [[ -n ${CODEX_ENVIRONMENT_ID:-} ]]; then bash "$ROOT/scripts/cloud-gh.sh"; fi
  exit 0
fi

xcode_options=(--target "$skills_target")
if [[ $runtime == codex ]]; then xcode_options+=(--groups "$groups/sources"); fi
python3 "$ROOT/scripts/link_xcode_skills.py" "${xcode_options[@]}"

if [[ $runtime == claude ]]; then
  python3 "$ROOT/scripts/configure-claude.py" --settings "$claude_config_dir/settings.json"
else
  python3 "$ROOT/scripts/configure-codex.py" \
    --config "$codex_home/config.toml" \
    --codex-home "$codex_home" \
    --mcp-servers "$ROOT/config/codex-mcp-servers.json" \
    --plugins "$ROOT/config/codex-plugins.txt"
  # Codex copies a plugin when it installs it, so pick up the skills that just changed.
  if [[ -f $groups/installed.json ]]; then
    script=$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["script"])' "$groups/installed.json")
    python3 "$script" apply
    echo "$grouped skills load from skill groups."
  fi
  # global/hooks/device_update_check.py compares the commit with the checkout to say when setup is
  # due. It runs private scripts with this Python, because a hook can start under an older one.
  mkdir -p "$codex_home/local"
  {
    git -C "$ROOT" rev-parse HEAD
    python3 -c 'import sys; print(sys.executable)'
  } >"$codex_home/local/device-setup"
fi

echo "$runtime links and routing settings are configured."
