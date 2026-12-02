#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 1 || $1 != *.typ || ! -f $1 ]]; then
  echo "Usage: $0 <file.typ> (run from the project's root)" >&2
  exit 2
fi

if ! roman=$(kpsewhich lmroman10-regular.otf) || ! math=$(kpsewhich latinmodern-math.otf); then
  echo "Latin Modern Roman and Math are required. Install them with TeX Live or TinyTeX." >&2
  exit 1
fi

version=0.15.1
bin_dir="$HOME/.local/bin"
typst="$bin_dir/typst-$version"
if [[ ! -x $typst ]]; then
  case "$(uname -s):$(uname -m)" in
    Linux:x86_64)
      target=x86_64-unknown-linux-musl
      digest=a6d077d0a95eed5a2eba715b2dae06be954f624ccbf85758a03f389ded33118c
      ;;
    Linux:aarch64)
      target=aarch64-unknown-linux-musl
      digest=5aa8d74a3d906e60ea12a66ac2f37f8eef1b14cbad7182a745e393a10c23dcee
      ;;
    *)
      echo "Install Typst $version for this platform at $typst." >&2
      exit 1
      ;;
  esac
  mkdir -p "$bin_dir"
  stage=$(mktemp -d "$bin_dir/.typst-$version.XXXXXX")
  trap 'rm -r -- "$stage"' EXIT
  archive="typst-$target.tar.xz"
  curl -fLsS --retry 2 "https://github.com/typst/typst/releases/download/v$version/$archive" -o "$stage/$archive"
  printf '%s  %s\n' "$digest" "$stage/$archive" | sha256sum --check --status
  tar -xJf "$stage/$archive" -C "$stage" "typst-$target/typst"
  mv -- "$stage/typst-$target/typst" "$typst"
fi

if [[ $("$typst" --version) != "typst $version ("* ]]; then
  echo "Expected Typst $version at $typst." >&2
  exit 1
fi

"$typst" compile --root "$PWD" --format pdf \
  --ignore-system-fonts --ignore-embedded-fonts \
  --font-path "$(dirname "$roman")" --font-path "$(dirname "$math")" \
  -- "$1" "${1%.typ}.pdf"
