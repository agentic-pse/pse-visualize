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

# Prefer a Typst 0.15 or newer on PATH; PSE_USE_PINNED_TYPST=1 asks for the pinned release.
if [[ ${PSE_USE_PINNED_TYPST:-} != 1 ]] && on_path=$(command -v typst) &&
  [[ $("$on_path" --version) =~ ^typst\ ([0-9]+)\.([0-9]+)\. ]] &&
  ((BASH_REMATCH[1] > 0 || BASH_REMATCH[2] >= 15)); then
  typst=$on_path
else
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
      Darwin:arm64|Darwin:aarch64)
        target=aarch64-apple-darwin
        digest=48f62ed034aa3a7978309579ac6ca00045e2ef0da73114e8af27cfd8e74dc05a
        ;;
      Darwin:x86_64)
        target=x86_64-apple-darwin
        digest=7f9fdd9584866245de9a79e0add8f9236fae6f40a8a45e2c4771ccc14db4e0fa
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
    if command -v sha256sum >/dev/null 2>&1; then
      printf '%s  %s\n' "$digest" "$stage/$archive" | sha256sum --check --status
    elif command -v shasum >/dev/null 2>&1; then
      printf '%s  %s\n' "$digest" "$stage/$archive" | shasum -a 256 -c >/dev/null
    else
      echo "sha256sum or shasum is required to verify Typst $version." >&2
      exit 1
    fi
    tar -xJf "$stage/$archive" -C "$stage" "typst-$target/typst"
    mv -- "$stage/typst-$target/typst" "$typst"
  fi

  if [[ $("$typst" --version) != "typst $version ("* ]]; then
    echo "Expected Typst $version at $typst." >&2
    exit 1
  fi
fi

"$typst" compile --root "$PWD" --format pdf \
  --ignore-system-fonts --ignore-embedded-fonts \
  --font-path "$(dirname "$roman")" --font-path "$(dirname "$math")" \
  -- "$1" "${1%.typ}.pdf"
