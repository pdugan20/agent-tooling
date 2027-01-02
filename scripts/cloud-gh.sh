#!/usr/bin/env bash
# Install a current GitHub CLI in Codex Cloud. Cloud's own copy was 2.46.0 on January 1, 2027, and some skills need
# "gh api --slurp", which came in 2.48.0 (https://github.com/cli/cli/releases/tag/v2.48.0).
# bootstrap.sh --cloud runs this, so an environment gets it the next time it's published.
# A gh that a project put in ~/.local/bin is left alone.
set -euo pipefail

version=2.108.0
# From https://github.com/cli/cli/releases/download/v2.108.0/gh_2.108.0_checksums.txt
checksum=09e70fd99387e52be0194131aafbac111d3404970ccc0a936f77654bba5f691e

[[ $(uname -sm) == "Linux x86_64" ]] || {
  echo "cloud-gh.sh is for Linux x86_64." >&2
  exit 1
}
bin=$HOME/.local/bin
folder=$HOME/.local/gh-$version
if [[ -e $bin/gh && ! (-L $bin/gh && $(readlink "$bin/gh") == "$HOME/.local/gh-"*) ]]; then
  echo "GitHub CLI: using the project's own, $("$bin/gh" --version | head -n 1)"
  exit
fi
if [[ ! -x $folder/bin/gh ]]; then
  mkdir -p "$bin"
  stage=$(mktemp -d "$HOME/.local/gh-install.XXXXXXXX")
  trap 'rm -rf -- "$stage"' EXIT
  curl -fsSL --proto '=https' --proto-redir '=https' --retry 2 -o "$stage/gh.tar.gz" \
    "https://github.com/cli/cli/releases/download/v$version/gh_${version}_linux_amd64.tar.gz"
  echo "$checksum  $stage/gh.tar.gz" | sha256sum --check --quiet
  mkdir "$stage/gh"
  tar -xzf "$stage/gh.tar.gz" -C "$stage/gh" --strip-components=1
  "$stage/gh/bin/gh" --version >/dev/null
  # Moved last, so a run that stops halfway never leaves a folder that looks finished.
  mv -T "$stage/gh" "$folder"
fi
ln -sfn "$folder/bin/gh" "$bin/gh"
echo "GitHub CLI: $("$bin/gh" --version | head -n 1)"
