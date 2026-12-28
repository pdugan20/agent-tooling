#!/usr/bin/env bash
# Run from the app checkout in a private Codex Cloud task.
set -euo pipefail

die() {
  printf '%s\n' "$*" >&2
  exit 1
}

[[ $# == 0 || ($# == 1 && $1 == --node) ]] || die "Usage: bash cloud-ios.sh [--node]"
[[ $(uname -sm) == "Linux x86_64" && $EUID != 0 ]] || die "Use a regular user on Linux x86_64."
tools=$(cd "$(dirname "$0")/.." && pwd -P)
app=$(pwd -P)
[[ $app != "$tools" ]] || die "Start in the iOS app checkout."
bin="$HOME/.local/bin"
for dir in "$app/.agents" "$app/.agents/skills" "$HOME/.local" "$bin" "$HOME/.agents" "$HOME/.agents/skills"; do
  [[ ! -L $dir ]] || die "Check the directory link at $dir."
done
export PATH="$bin:$PATH"

# Deliberately exclude owner-only workflows and unrelated project skills.
skills=("$tools/.agents/skills/swiftui-pro" "$tools/.agents/skills/ios-accessibility")
restricted="$app/.agents/owner-approved-skills.txt"
for name in hig swift-concurrency swift-testing widgetkit ios-liquid-glass storekit swift-testing-pro swiftdata-pro; do
  folder="$app/.agents/skills/$name"
  case "$name" in
    hig | swift-concurrency | swift-testing | widgetkit) ;;
    *) [[ -e $folder || -L $folder ]] || continue ;;
  esac
  [[ -s $folder/SKILL.md && ! -L $folder && ! -L $folder/SKILL.md ]] || die "Check the skill source at $folder."
  if [[ -e $restricted || -L $restricted ]]; then
    [[ -f $restricted && ! -L $restricted ]] || die "Check the owner list."
    awk -v name="$name" '$1 == name {exit 1}' "$restricted" || die "Check owner approval for $name."
  fi
  skills+=("$folder")
done

# A warm task should need no more writes to the home directories.
links_ready() {
  local codex=${CODEX_HOME:-$HOME/.codex} name source link
  [[ $codex/AGENTS.md -ef $tools/global/AGENTS.md && $codex/reference -ef $tools/global/reference ]] || return 1
  local sources=("${skills[@]}")
  while IFS= read -r name || [[ -n $name ]]; do
    [[ -z $name || $name == \#* ]] || sources+=("$tools/.agents/skills/$name")
  done <"$tools/config/cloud-skills.txt" || return 1
  for source in "${sources[@]}"; do
    link="$HOME/.agents/skills/${source##*/}"
    [[ -L $link && $link -ef $source && -s $link/SKILL.md ]] || return 1
  done
}
if ! links_ready; then
  bash "$tools/scripts/bootstrap.sh" --cloud --add-only "${skills[@]}"
  links_ready || die "Check the guide and skill links."
fi

# Stage on the same filesystem. Never overwrite a tool or unpack an unchecked archive.
stage=""
download_release() {
  local name=$1 url=$2 checksum=$3 dest="$HOME/.local/$1" tool
  shift 3
  if [[ -z $stage ]]; then
    mkdir -p "$bin"
    stage=$(mktemp -d "$HOME/.local/cloud-ios.XXXXXXXX")
    trap 'rm -rf -- "$stage"' EXIT
  fi
  curl -fsSL --proto '=https' --proto-redir '=https' --retry 2 "$url" >"$stage/archive"
  printf '%s  %s\n' "$checksum" "$stage/archive" | sha256sum -c -
  mkdir "$stage/$name"
  tar -xf "$stage/archive" -C "$stage/$name" --strip-components=1
  for tool in "$@"; do
    [[ -x $stage/$name/$tool ]] || die "Missing $tool in $name."
  done
  printf '%s\n' "$checksum" >"$stage/$name/.cloud-ios-sha256"
  mv -T -n "$stage/$name" "$dest"
  [[ ! -d $stage/$name ]] || die "Another install created $dest."
}

install_release() {
  local name=$1 url=$2 checksum=$3 dest="$HOME/.local/$1" tool link
  shift 3
  [[ ! -L $dest ]] || die "Check existing installation at $dest."
  if [[ -e $dest ]]; then
    [[ -f $dest/.cloud-ios-sha256 && ! -L $dest/.cloud-ios-sha256 &&
      $(<"$dest/.cloud-ios-sha256") == "$checksum" ]] || die "Check existing installation at $dest."
  fi
  for tool in "$@"; do
    link="$bin/${tool##*/}"
    [[ ! -e $link && ! -L $link ]] || [[ -L $link && $(readlink "$link") == "$dest/$tool" ]] ||
      die "Refusing to replace $link."
  done
  if [[ ! -e $dest ]]; then download_release "$name" "$url" "$checksum" "$@"; fi
  if [[ ! -d $bin ]]; then mkdir -p "$bin"; fi
  for tool in "$@"; do
    [[ -x $dest/$tool ]] || die "Missing $tool in $name."
    link="$bin/${tool##*/}"
    if [[ ! -L $link ]]; then ln -s "$dest/$tool" "$link"; fi
    [[ $link -ef $dest/$tool ]] || die "Check $link."
  done
  hash -r
}

has_swift() {
  local version
  version=$(swift --version 2>/dev/null) && [[ $version =~ Swift\ version\ 6\.4\.4([[:space:]]|$) ]]
}
swift_url=https://download.swift.org/swift-6.4.4-release/debian12/swift-6.4.4-RELEASE
if [[ -f $HOME/.local/swift-6.4.4/.cloud-ios-sha256 ]] || ! has_swift; then
  install_release swift-6.4.4 "$swift_url/swift-6.4.4-RELEASE-debian12.tar.gz" \
    15e73fd753ee52587b779ecde8bb0635ad96e6eb5fb21d5e6216a41f009b64aa usr/bin/swift usr/bin/swiftc
fi
has_swift || die "Check which swift is on PATH."
swift --version

if [[ $# == 1 ]]; then
  if [[ -f $HOME/.local/node-v26.13.0/.cloud-ios-sha256 || $(node --version 2>/dev/null || true) != v26.13.0 ]]; then
    install_release node-v26.13.0 https://nodejs.org/dist/v26.13.0/node-v26.13.0-linux-x64.tar.xz \
      d28a96af6c38596f6d9d97c0ee531c13d238d757742387d1928de822d959e997 bin/node bin/npm bin/npx
  fi
  [[ $(node --version) == v26.13.0 ]] || die "Check which node is on PATH."
  node --version
  npm --version
fi
