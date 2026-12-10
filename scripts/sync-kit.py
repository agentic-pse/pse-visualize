#!/usr/bin/env python3
"""Compute, verify, and synchronize SHA-256 hashes of the shared PSE kit."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys


ROOT = Path(__file__).resolve().parents[1]
LOCK_FILENAME = "kit.lock.json"
LOCK_SCHEMA = 1

REQUIRED_PAYLOAD_KIT = (
    "plugin/kit/BANNED.md",
    "plugin/kit/CONTRACT.md",
    "plugin/kit/check_prose.py",
    "plugin/kit/manuscript_text.py",
    "plugin/kit/pse_contract.py",
)
REQUIRED_REPO_KIT = (
    ".github/check-public-hygiene.sh",
    "install.py",
    "install.sh",
    "scripts/check-installed.py",
    "scripts/package_inventory.py",
    "scripts/sync-kit.py",
    "tests/test_install_script.py",
    "tests/test_skill_triggers.py",
)
OPTIONAL_REPO_KIT = (
    "tests/test_payload.py",
)
ALLOWED_REPO_KIT = frozenset(REQUIRED_REPO_KIT) | frozenset(OPTIONAL_REPO_KIT)


def _safe_stale_kit_path(target_root: Path, rel: str) -> Path | None:
    if not isinstance(rel, str) or rel.startswith("/") or "\\" in rel:
        return None
    parts = rel.split("/")
    if any(part in ("", ".", "..") for part in parts):
        return None
    if not (rel.startswith("plugin/kit/") or rel in ALLOWED_REPO_KIT):
        return None
    current = target_root
    for part in parts[:-1]:
        current = current / part
        if current.is_symlink():
            return None
    candidate = current / parts[-1]
    resolved_root = target_root.resolve()
    try:
        parent_resolved = candidate.parent.resolve()
    except OSError:
        return None
    if not parent_resolved.is_relative_to(resolved_root):
        return None
    if rel.startswith("plugin/kit/"):
        kit_root = target_root / "plugin" / "kit"
        if kit_root.is_symlink() or (kit_root.exists() and not parent_resolved.is_relative_to(kit_root.resolve())):
            return None
    return candidate


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def kit_paths(root: Path) -> list[str]:
    paths: set[str] = set(REQUIRED_PAYLOAD_KIT) | set(REQUIRED_REPO_KIT)
    kit_dir = root / "plugin/kit"
    if kit_dir.is_dir():
        for item in kit_dir.rglob("*"):
            if not item.is_file():
                continue
            rel = item.relative_to(root)
            if "__pycache__" in rel.parts or item.suffix in {".pyc", ".pyo"}:
                continue
            paths.add(rel.as_posix())
    for optional in OPTIONAL_REPO_KIT:
        if (root / optional).is_file():
            paths.add(optional)
    return sorted(paths)


def collect_kit_hashes(root: Path) -> dict[str, str]:
    hashes: dict[str, str] = {}
    missing: list[str] = []
    for rel in kit_paths(root):
        target = root / rel
        if not target.is_file():
            missing.append(rel)
            continue
        hashes[rel] = sha256_file(target)
    if missing:
        raise RuntimeError(f"missing required kit file(s): {', '.join(missing)}")
    return hashes


def write_lock(root: Path) -> Path:
    hashes = collect_kit_hashes(root)
    lock_path = root / LOCK_FILENAME
    payload = {"schema": LOCK_SCHEMA, "files": hashes}
    lock_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return lock_path


def check_lock(root: Path) -> list[str]:
    lock_path = root / LOCK_FILENAME
    if not lock_path.is_file():
        return [f"{LOCK_FILENAME} does not exist at {lock_path}"]
    try:
        data = json.loads(lock_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [f"cannot parse {lock_path}: {exc}"]
    if not isinstance(data, dict) or data.get("schema") != LOCK_SCHEMA or not isinstance(data.get("files"), dict):
        return [f"{lock_path} must have schema={LOCK_SCHEMA} and a 'files' mapping"]
    recorded: dict[str, str] = data["files"]
    try:
        actual = collect_kit_hashes(root)
    except RuntimeError as exc:
        return [str(exc)]

    errors: list[str] = []
    for rel in sorted(set(recorded) | set(actual)):
        if rel not in actual:
            errors.append(f"{rel}: listed in {LOCK_FILENAME} but missing on disk")
        elif rel not in recorded:
            errors.append(f"{rel}: present in kit on disk but missing from {LOCK_FILENAME}")
        elif recorded[rel] != actual[rel]:
            errors.append(f"{rel}: sha256 mismatch (lock {recorded[rel][:12]} != disk {actual[rel][:12]})")
    return errors


def sync_to(source_root: Path, target_root: Path) -> list[str]:
    errors = check_lock(source_root)
    if errors:
        raise RuntimeError(f"source kit lock is not clean:\n  " + "\n  ".join(errors))
    hashes = collect_kit_hashes(source_root)
    previous_lock = target_root / LOCK_FILENAME
    if previous_lock.is_file():
        try:
            loaded = json.loads(previous_lock.read_text(encoding="utf-8"))
            old_files = loaded.get("files", {}) if isinstance(loaded, dict) else {}
        except (OSError, ValueError):
            old_files = {}
        if not isinstance(old_files, dict):
            old_files = {}
        for stale in sorted(set(old_files) - set(hashes)):
            stale_path = _safe_stale_kit_path(target_root, stale)
            if stale_path is not None and (stale_path.is_file() or stale_path.is_symlink()):
                stale_path.unlink()
    target_kit_dir = target_root / "plugin" / "kit"
    if target_kit_dir.is_dir() and not target_kit_dir.is_symlink():
        for existing in sorted(target_kit_dir.rglob("*")):
            if not (existing.is_file() or existing.is_symlink()) or "__pycache__" in existing.parts or existing.suffix in (".pyc", ".pyo"):
                continue
            rel = existing.relative_to(target_root).as_posix()
            if rel not in hashes and _safe_stale_kit_path(target_root, rel) is not None:
                existing.unlink()
    copied: list[str] = []
    for rel in hashes:
        src = source_root / rel
        dst = target_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        copied.append(rel)
    shutil.copy2(source_root / LOCK_FILENAME, target_root / LOCK_FILENAME)
    target_errors = check_lock(target_root)
    if target_errors:
        raise RuntimeError(f"target kit lock failed after sync:\n  " + "\n  ".join(target_errors))
    return copied


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository root containing plugin/kit and kit.lock.json")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write-lock", action="store_true", help="Write kit.lock.json from current kit files")
    mode.add_argument("--check-lock", action="store_true", help="Verify kit files match kit.lock.json byte-for-byte")
    mode.add_argument("--sync-to", type=Path, action="append", help="Copy canonical kit files and kit.lock.json to target repo root")
    args = parser.parse_args(argv)
    root = args.root.resolve()

    try:
        if args.write_lock:
            lock_path = write_lock(root)
            print(f"Wrote {lock_path}")
            return 0
        if args.check_lock:
            errors = check_lock(root)
            if errors:
                for line in errors:
                    print(f"kit lock failure: {line}", file=sys.stderr)
                return 1
            print(f"Kit lock verified ({LOCK_FILENAME}).")
            return 0
        for target in args.sync_to or ():
            copied = sync_to(root, target.resolve())
            print(f"Synchronized {len(copied)} kit files to {target.resolve()}")
    except (OSError, RuntimeError) as exc:
        print(f"sync-kit.py: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
