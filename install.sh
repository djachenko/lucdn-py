#!/bin/bash
set -eu

if ! command -v pipx >/dev/null 2>&1; then
  echo "pipx is required: https://pipx.pypa.io/stable/installation/" >&2
  exit 1
fi

case "${1:-}" in
  --local)
    if [[ ${BASH_SOURCE[0]} == /dev/* || ! -f ${BASH_SOURCE[0]} ]]; then
      echo "Run --local from an install.sh file in a LuCDN checkout." >&2
      exit 1
    fi
    source_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
    pipx install --force "$source_dir"
    ;;
  "")
    release_url=$(curl -fsSLI -o /dev/null -w '%{url_effective}' https://github.com/djachenko/lucdn-py/releases/latest)
    case "$release_url" in
      https://github.com/djachenko/lucdn-py/releases/tag/*) ;;
      *) echo "Could not detect the latest LuCDN release." >&2; exit 1 ;;
    esac
    version=${release_url##*/}
    [[ -n "$version" ]] || { echo "Empty release tag." >&2; exit 1; }
    pipx install --force "https://github.com/djachenko/lucdn-py/archive/refs/tags/${version}.tar.gz"
    ;;
  *)
    echo "Usage: install.sh [--local]" >&2
    exit 2
    ;;
esac
