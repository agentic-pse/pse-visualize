#!/usr/bin/env bash
set -euo pipefail

repository_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
codex_bin="${PSE_CODEX_BIN-codex}"
plugin_name="pse-visualize"
marketplace_name="pse-visualize"
plugin_id="${plugin_name}@${marketplace_name}"

usage() {
  echo "Usage: $0 --check | $0 --validate" >&2
}

mode=""
case "${1:-}" in
  --check|--validate) [[ $# -eq 1 ]] || { usage; exit 2; }; mode="${1#--}" ;;
  *) usage; exit 2 ;;
esac

if [[ "$mode" == validate && ( -n "$(git -C "$repository_root" status --porcelain --untracked-files=no -- .)" || -n "$(git -C "$repository_root" status --porcelain -- plugin scripts .claude-plugin)" ) ]]; then
  echo "Refusing to deploy an uncommitted source tree." >&2
  exit 1
fi

if [[ "$mode" == validate ]]; then
  command -v "$codex_bin" >/dev/null || { echo "Codex plugin capability unavailable: supported codex CLI is missing." >&2; exit 1; }
  codex_state="$(python3 - "$repository_root" "$codex_bin" "$plugin_name" "$marketplace_name" <<'PY'
import json, os, subprocess, sys, tomllib
from pathlib import Path
root = Path(sys.argv[1]).resolve()
plugin_name, marketplace_name = sys.argv[3], sys.argv[4]
plugin_id = f"{plugin_name}@{marketplace_name}"
config_path = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "config.toml"
config = tomllib.loads(config_path.read_text()) if config_path.is_file() else {}
registered = config.get("marketplaces", {})
plugins = config.get("plugins", {})

def codex(*args):
    return json.loads(subprocess.check_output([sys.argv[2], "plugin", *args, "--json"], text=True))

marketplaces = [item for item in codex("marketplace", "list").get("marketplaces", []) if item.get("name") == marketplace_name]
if marketplaces and Path(marketplaces[0].get("root", "")).resolve() != root:
    raise SystemExit(f"Codex marketplace '{marketplace_name}' is rooted at {marketplaces[0].get('root')}, not {root}; remove it with `codex plugin marketplace remove {marketplace_name}` first.")
entries = [entry for entry in codex("list").get("installed", []) if entry.get("installed")]
others = sorted({entry.get("pluginId") for entry in entries
                 if str(entry.get("pluginId", "")).split("@", 1)[0] == plugin_name and entry.get("pluginId") != plugin_id})
if others:
    raise SystemExit(f"Another {plugin_name} install would duplicate every skill: {others}; remove each with `codex plugin remove <id>` first.")
listed = {entry["pluginId"]: entry for entry in entries}
previous = plugins.get(plugin_id, listed.get(plugin_id, {}))
present = marketplace_name in registered if config_path.is_file() else bool(marketplaces)
print(int(present), int(plugin_id in listed), str(previous.get("enabled", True)).lower())
PY
)"
  read -r marketplace_was_present plugin_was_installed codex_enabled <<<"$codex_state"
fi

python3 "$repository_root/scripts/package_inventory.py" check "$plugin_name"
"$repository_root/scripts/validate.sh"

transaction="$(mktemp -d /tmp/pse-visualize-runtime.XXXXXX)"
trap 'rm -rf -- "$transaction"' EXIT

plugin_commit="$(git -C "$repository_root" rev-parse HEAD)"
plugin_identity="$(python3 "$repository_root/scripts/package_inventory.py" stage "$plugin_name" "$transaction/$plugin_name" --commit "$plugin_commit")"
payload_sha256="$(python3 -c 'import json,sys; print(json.load(sys.stdin)["runtimeTreeSha256"])' <<<"$plugin_identity")"

identity_json() {
  python3 -c 'import json,sys; print(json.dumps({"payloadSha256":sys.argv[1],"pluginCommit":sys.argv[2],"status":sys.argv[3]}, sort_keys=True))' "$payload_sha256" "$plugin_commit" "$1"
}

if [[ "$mode" == check ]]; then
  identity_json "staged payload check passed"
  exit 0
fi

committed=0
marketplace_added=0
plugin_added=0

rollback() {
  local exit_status=$?
  if [[ "$committed" -eq 1 ]]; then
    rm -rf -- "$transaction"
    return "$exit_status"
  fi
  local rollback_failed=0
  if [[ "$plugin_added" -eq 1 && "$plugin_was_installed" -eq 0 ]]; then
    if ! "$codex_bin" plugin remove "$plugin_id" --json >/dev/null; then
      echo "Rollback failed while removing $plugin_id." >&2
      rollback_failed=1
    fi
  elif [[ "$plugin_added" -eq 1 ]]; then
    echo "$plugin_id was already installed; it stays installed with this commit's refreshed cache." >&2
  fi
  if [[ "$marketplace_added" -eq 1 ]]; then
    if ! "$codex_bin" plugin marketplace remove "$marketplace_name" --json >/dev/null; then
      echo "Rollback failed while removing the $marketplace_name marketplace registration." >&2
      rollback_failed=1
    fi
  fi
  if [[ "$rollback_failed" -ne 0 ]]; then
    echo "Rollback failed; transaction preserved at $transaction for recovery." >&2
    return "$exit_status"
  fi
  rm -rf -- "$transaction"
  return "$exit_status"
}
trap rollback EXIT

if [[ "$marketplace_was_present" -eq 0 ]]; then
  "$codex_bin" plugin marketplace add "$repository_root" --json >/dev/null
  marketplace_added=1
fi
plugin_added=1
"$codex_bin" plugin add "$plugin_id" --json >/dev/null
if [[ "${PSE_FAIL_AT-}" == "late:after-install" ]]; then
  echo "Injected failure at late:after-install" >&2
  exit 1
fi

python3 "$repository_root/scripts/check-installed.py" --plugin "$plugin_name" --marketplace "$marketplace_name" --refresh-claude --codex-enabled "$codex_enabled"
committed=1
identity_json "installed payload check passed"
echo "Installed $plugin_id from the repository marketplace (Codex, and Claude Code where registered)."
