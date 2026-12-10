#!/usr/bin/env python3
"""Verify that Codex and Claude Code have this repository's plugin installed from its marketplace.

With --refresh-claude, first refresh each Claude Code copy from this checkout.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import itertools
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import sys
import threading
import time

from package_inventory import PLUGIN_NAME, ROOT, package, runtime_payload, source_root

_WORKFLOW_SCRIPTS = ROOT / "plugin/scripts/workflow"
if (_WORKFLOW_SCRIPTS / "install_pse_hooks.py").is_file():
    sys.path.insert(0, str(_WORKFLOW_SCRIPTS))
    from install_pse_hooks import codex_app_server, migrate_user_registration  # noqa: E402
else:
    codex_app_server = None
    migrate_user_registration = None


def _default_marketplace_name() -> str:
    catalog = ROOT / ".claude-plugin/marketplace.json"
    if catalog.is_file():
        return json.loads(catalog.read_text(encoding="utf-8"))["name"]
    return PLUGIN_NAME


MARKETPLACE_NAME = _default_marketplace_name()
PLUGIN_ID = f"{PLUGIN_NAME}@{MARKETPLACE_NAME}"


@contextmanager
def _fallback_codex_app_server(codex: str, client_name: str):
    deadline = time.monotonic() + 30
    proc = subprocess.Popen(
        [codex, "app-server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, text=True,
    )
    lines: queue.Queue = queue.Queue()
    threading.Thread(
        target=lambda: ([lines.put(line) for line in proc.stdout], lines.put(None)),
        daemon=True,
    ).start()
    identifiers = itertools.count(1)

    def send(message: dict) -> None:
        proc.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
        proc.stdin.flush()

    def call(method: str, params: dict) -> dict:
        identifier = next(identifiers)
        send({"id": identifier, "method": method, "params": params})
        while True:
            try:
                line = lines.get(timeout=max(deadline - time.monotonic(), 0))
            except queue.Empty as exc:
                raise RuntimeError("codex app-server timed out") from exc
            if line is None:
                raise RuntimeError("codex app-server exited early")
            try:
                reply = json.loads(line)
            except ValueError:
                continue
            if reply.get("id") == identifier:
                if "error" in reply:
                    raise RuntimeError(f"codex app-server rejected {method}: {reply['error']}")
                return reply["result"]

    try:
        call("initialize", {"clientInfo": {"name": client_name, "version": "0"}})
        send({"method": "initialized"})
        yield call
    finally:
        proc.kill()
        proc.wait()


def claude_config_dirs() -> list[Path]:
    """Claude Code config homes in use; PSE_CLAUDE_CONFIG_DIRS (os.pathsep-separated) overrides."""
    value = os.environ.get("PSE_CLAUDE_CONFIG_DIRS")
    homes = value.split(os.pathsep) if value is not None else [
        # A session may run under another profile; check the default one too.
        os.environ.get("CLAUDE_CONFIG_DIR"),
        Path.home() / ".claude",
    ]
    return list(dict.fromkeys(Path(home).resolve() for home in homes if home and Path(home).is_dir()))


def claude_enabled(home: Path, entry: dict) -> bool:
    scope = entry["scope"]
    if scope == "user":
        settings = home / "settings.json"
    else:
        filename = {"project": "settings.json", "local": "settings.local.json"}[scope]
        settings = Path(entry["projectPath"]) / ".claude" / filename
    data = json.loads(settings.read_text(encoding="utf-8")) if settings.is_file() else {}
    return data.get("enabledPlugins", {}).get(entry["id"], entry.get("enabled", True))


def claude_copies(
    claude: str,
    refresh: bool,
    plugin_name: str = PLUGIN_NAME,
    marketplace_name: str = MARKETPLACE_NAME,
) -> list[dict]:
    plugin_id = f"{plugin_name}@{marketplace_name}"

    def run(home: Path, *args: str, cwd: Path = ROOT) -> str:
        return subprocess.run(
            [claude, "plugin", *args, "--json"], cwd=cwd,
            env=os.environ | {"CLAUDE_CONFIG_DIR": str(home)},
            text=True, capture_output=True, check=True,
        ).stdout

    source = runtime_payload(source_root(package(plugin_name)))

    def verify(entry: dict, home: Path) -> None:
        installed = runtime_payload(Path(entry["installPath"]))
        # Claude leaves this marker in caches that it refreshes in place.
        installed.pop(".orphaned_at", None)
        if installed != source:
            raise RuntimeError(f"Claude copy {entry['installPath']} ({home}, {entry['scope']}) differs from the source payload")

    def scope_key(entry: dict) -> tuple[str, str | None]:
        return entry["scope"], entry.get("projectPath")

    # Marketplace and cache operations are shared. Each profile still owns
    # its user settings, including enablement and hooks.
    groups: dict[Path, list[Path]] = {}
    for home in claude_config_dirs():
        groups.setdefault((home / "plugins").resolve(), []).append(home)

    report = []
    for profiles in groups.values():
        home = profiles[0]
        markets = {item["name"]: item for item in json.loads(run(home, "marketplace", "list"))}
        entries = json.loads(run(home, "list"))
        marketplace = markets.get(marketplace_name)
        if marketplace:
            root = Path(marketplace.get("path") or marketplace.get("installLocation") or "").resolve()
            if root != ROOT:
                raise RuntimeError(f"Claude marketplace '{marketplace_name}' in {home} is rooted at {root}, expected {ROOT}")
            if refresh:
                run(home, "marketplace", "update", marketplace_name)
        else:
            for profile in profiles:
                report.append({"configDir": str(profile), "state": f"{marketplace_name} marketplace not registered; skipped"})
            continue

        installed = {scope_key(entry): entry for entry in entries if entry.get("id") == plugin_id}
        refreshed_entries: dict[tuple[str, str], dict] = {}
        for (scope, project_path), entry in installed.items():
            project = Path(project_path or ROOT)
            if not project.is_dir():
                report.append({"configDir": str(home), "scope": scope, "state": f"project {project} missing; skipped"})
                continue
            if refresh:
                run(home, "update", plugin_id, "--scope", scope, cwd=project)
                latest = {scope_key(item): item for item in json.loads(run(home, "list")) if item.get("id") == plugin_id}
                entry = latest.get((scope, project_path), entry)
            refreshed_entries[(scope, project_path)] = entry
            verify(entry, home)
        for profile in profiles:
            for (scope, project_path), entry in refreshed_entries.items():
                report.append({
                    "configDir": str(profile), "scope": scope, "installPath": entry["installPath"],
                    "enabled": claude_enabled(profile, entry), "matchesSource": True,
                })
    return report


def set_codex_enabled(codex: str, plugin_id: str, enabled: bool) -> None:
    # The plugin CLI installs and removes plugins. Use the host config API
    # to transfer a prior enabled setting without rewriting the TOML file.
    server = codex_app_server or _fallback_codex_app_server
    with server(codex, "pse-install") as call:
        result = call("config/value/write", {
            "keyPath": f'plugins."{plugin_id}".enabled', "value": enabled, "mergeStrategy": "replace",
            "filePath": None, "expectedVersion": None,
        })
        if result.get("status") != "ok":
            raise RuntimeError(f"Codex did not save the enabled setting for {plugin_id}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plugin", default=PLUGIN_NAME, help=f"plugin name (default: {PLUGIN_NAME})")
    parser.add_argument("--marketplace", default=MARKETPLACE_NAME, help=f"marketplace name (default: {MARKETPLACE_NAME})")
    parser.add_argument("--refresh-claude", action="store_true", help="refresh Claude copies from this checkout")
    parser.add_argument("--codex-enabled", choices=("true", "false"), help="enabled state captured before refreshing Codex")
    args = parser.parse_args()
    plugin_name = args.plugin
    marketplace_name = args.marketplace
    plugin_id = f"{plugin_name}@{marketplace_name}"
    refresh = args.refresh_claude
    codex = os.environ.get("PSE_CODEX_BIN", "codex")
    claude = os.environ.get("PSE_CLAUDE_BIN", "claude")
    codex_home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    cache = codex_home / "plugins/cache" / marketplace_name / plugin_name / "local"

    def run(*command: str) -> dict:
        return json.loads(subprocess.run(
            [codex, "plugin", *command, "--json"], text=True, capture_output=True, check=True,
        ).stdout)

    try:
        listed = {entry["pluginId"]: entry for entry in run("list").get("installed", []) if entry.get("installed")}
        matching_ids = [identifier for identifier in listed if identifier.split("@", 1)[0] == plugin_name]
        if matching_ids != [plugin_id]:
            raise RuntimeError(f"expected only {plugin_id} installed, found {matching_ids or 'none'}")
        entry = listed[plugin_id]
        marketplace = (entry.get("marketplaceSource") or {}).get("source")
        if not marketplace or Path(marketplace).resolve() != ROOT:
            raise RuntimeError(f"{plugin_id} comes from {marketplace}, expected {ROOT}")
        if runtime_payload(cache) != runtime_payload(source_root(package(plugin_name))):
            raise RuntimeError(f"{cache} differs from the source payload; run `codex plugin add {plugin_id}`")
        enabled = entry["enabled"]
        if refresh and args.codex_enabled is not None:
            desired = args.codex_enabled == "true"
            if enabled != desired:
                set_codex_enabled(codex, plugin_id, desired)
                enabled = next(item["enabled"] for item in run("list")["installed"] if item["pluginId"] == plugin_id)
                if enabled != desired:
                    raise RuntimeError(f"Codex did not preserve the enabled setting for {plugin_id}")
        claude_report = (
            claude_copies(claude, refresh, plugin_name, marketplace_name) if shutil.which(claude)
            else "Claude Code CLI absent; Claude copy not checked"
        )
        if refresh and migrate_user_registration is not None:
            # Hook registrations are plain settings, so they refresh without the Claude CLI too.
            for profile in claude_config_dirs():
                migrate_user_registration(Path.home(), "claude", profile / "settings.json")
    except (OSError, RuntimeError, KeyError, StopIteration, subprocess.SubprocessError, ValueError) as exc:
        detail = f"{exc}: {exc.stderr.strip()}" if isinstance(exc, subprocess.CalledProcessError) and exc.stderr else exc
        print(f"PSE installed check failed: {detail}", file=sys.stderr)
        return 1
    print(json.dumps({
        "pluginId": plugin_id, "enabled": enabled, "marketplaceRoot": str(Path(marketplace).resolve()),
        "cache": str(cache), "claude": claude_report, "activeTaskLoadedState": "unverified",
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
