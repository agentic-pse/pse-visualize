#!/usr/bin/env python3
"""Install an Agentic PSE plugin payload as a full plugin or as flat, pack-selected skills.

Standard library only, so it runs unchanged on Linux, macOS, and Windows.
"""
from __future__ import annotations

import argparse
import json
import os
import posixpath
import re
import shutil
import sys
import tempfile
from pathlib import Path
from typing import NoReturn

SCRIPT_DIR = Path(__file__).resolve().parent
SOURCE_DIR = SCRIPT_DIR / "plugin"
PACKS_FILE = SOURCE_DIR / "packs.json"
PLUGIN_MANIFEST_FILE = SOURCE_DIR / ".claude-plugin" / "plugin.json"

REQUIRED_PAYLOAD_ITEMS = (
    ".codex-plugin", ".claude-plugin", ".antigravity-plugin", "kit", "LICENSE",
    "README.md", "packs.json", "references", "scripts", "skills",
)
OPTIONAL_PAYLOAD_ITEMS = ("assets",)
REQUIRED_SHARED_ITEMS = ("references", "scripts", "kit", "packs.json", "LICENSE", "README.md")
OPTIONAL_SHARED_ITEMS = ("assets",)
MANIFEST_SCHEMA = 1
IGNORED = shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo")
SKILL_REF = re.compile(r"(?<![\w.-])(pse(?:-[a-z]+)?):([a-z][a-z0-9-]*)(?![\w-])")
MD_LINK = re.compile(r"(\]\()([^)\s]+)(\))")


def _detect_plugin_meta() -> tuple[str, str]:
    try:
        data = json.loads(PLUGIN_MANIFEST_FILE.read_text(encoding="utf-8"))
        name = data.get("name") or "pse"
        display = data.get("displayName") or f"Agentic PSE ({name})"
        return str(name), str(display)
    except (OSError, ValueError):
        return "pse", "Agentic PSE"


PLUGIN_NAME, DISPLAY_NAME = _detect_plugin_meta()
ORG_PLUGIN_NAMES = ("pse", "pse-visualize", "pse-sources")
SOURCE_COMMIT_FILE = f"{PLUGIN_NAME}-source-commit"
SHARED_DIR = f"{PLUGIN_NAME}-shared"
MANIFEST = f".{PLUGIN_NAME}-install-manifest.json"
MANAGED_ITEMS = (*REQUIRED_PAYLOAD_ITEMS, *OPTIONAL_PAYLOAD_ITEMS, "BANNED.md", SOURCE_COMMIT_FILE)

USAGE_NOTES = f"""\
Install the {DISPLAY_NAME} plugin payload (plugin/) for any coding agent
or IDE that reads SKILL.md and AGENTS.md.

Layouts:
  plugin (default)  The complete plugin directory, copied or symlinked to
                    --target. Relative links from skills/ to references/,
                    kit/, and scripts/ stay intact.
  flat              One folder per selected skill, <target>/{PLUGIN_NAME}-<skill>/, plus
                    <target>/{SHARED_DIR}/ with references, scripts, kit, and assets.
                    Point --target at a host skills root that reads skills one
                    folder deep. Re-running adds and removes only the {PLUGIN_NAME}-*
                    folders recorded in {SHARED_DIR}/{MANIFEST}.

Plugin layout examples:
  Shared local install:      python3 install.py --target ~/.local/share/agentic-pse
  Antigravity, all projects: python3 install.py --target ~/.gemini/config/plugins/{PLUGIN_NAME}
  Antigravity workspace:     python3 install.py --target /path/to/project/.agents/plugins/{PLUGIN_NAME}
  Cursor workspace:          python3 install.py --target /path/to/project/.cursor/skills/{PLUGIN_NAME}

Flat layout examples:
  Claude Code, all projects: python3 install.py --layout flat --target ~/.claude/skills --packs all
  Codex, all projects:       python3 install.py --layout flat --target ~/.codex/skills --packs all
  OpenCode workspace:        python3 install.py --layout flat --target /path/to/project/.opencode/skills
  Windsurf workspace:        python3 install.py --layout flat --target /path/to/project/.windsurf/skills
  GitHub Copilot workspace:  python3 install.py --layout flat --target /path/to/project/.github/skills
  Native Windows:            py install.py --layout flat --target %USERPROFILE%\\.claude\\skills

Notes:
  - Flat layout installs always-on pack(s) automatically; list packs with --list-packs.
  - Requires Python 3.11+ and its standard library only; no dependency on uv,
    pse-zotero, tar, bash, or a host CLI. ./install.sh forwards to this script.
"""


class InstallError(Exception):
    pass


def die(message: str) -> NoReturn:
    raise InstallError(message)


def say(message: str) -> None:
    print(message)


def load_plugin_name() -> str:
    try:
        name = json.loads(PLUGIN_MANIFEST_FILE.read_text(encoding="utf-8")).get("name")
    except (OSError, ValueError) as error:
        die(f"Cannot read plugin manifest {PLUGIN_MANIFEST_FILE}: {error}")
    if not isinstance(name, str) or not re.fullmatch(r"pse(?:-[a-z0-9]+)*", name):
        die(f"Invalid plugin name in {PLUGIN_MANIFEST_FILE}: {name!r}")
    return name


def readiness_relpath() -> str:
    matches = sorted(SOURCE_DIR.glob("scripts/*/check_readiness.py"))
    return matches[0].relative_to(SOURCE_DIR).as_posix() if matches else "scripts/workflow/check_readiness.py"


# ----------------------------------------------------------------------------- paths


def normalize_path(raw: str) -> str:
    """Absolute path that dereferences existing ancestors but keeps a final symlink.

    Refuses '..' after a non-existent component, so a typo cannot climb into a
    real directory and clobber it.
    """
    candidate = raw if os.path.isabs(raw) else os.path.join(os.getcwd(), raw)
    drive, rest = os.path.splitdrive(candidate)
    if os.altsep:
        rest = rest.replace(os.altsep, os.sep)
    rest = rest.rstrip(os.sep) or os.sep
    explicit_dot_end = rest == "." or rest.endswith(os.sep + ".")
    segments = [segment for segment in rest.split(os.sep) if segment not in ("", ".")]

    existing = drive + os.sep
    suffix: list[str] = []
    for index, segment in enumerate(segments):
        is_last = index == len(segments) - 1 and not explicit_dot_end
        if segment == "..":
            if suffix:
                die(f"Refusing --target containing '..' after non-existent path component: {raw}")
            if not os.path.isdir(existing):
                die(f"Parent path is not a directory: {existing}")
            existing = os.path.realpath(os.path.join(existing, ".."))
            continue
        if suffix:
            suffix.append(segment)
            continue
        following = os.path.join(existing, segment)
        if is_last and os.path.islink(following):
            existing = following
        elif os.path.isdir(following):
            existing = os.path.realpath(following)
        elif os.path.islink(following):
            die(f"Parent path is a broken symlink: {following}")
        elif os.path.exists(following):
            if not is_last:
                die(f"Parent path is not a directory: {following}")
            existing = following
        else:
            suffix = [segment]
    return os.path.join(existing, *suffix)


def same_path(left: str, right: str) -> bool:
    return os.path.normcase(left) == os.path.normcase(right)


def is_inside(child: str, parent: str) -> bool:
    child, parent = os.path.normcase(child), os.path.normcase(parent.rstrip(os.sep))
    return child.startswith(parent + os.sep)


def check_safe_target(raw: str, target: str) -> None:
    if not raw:
        die("--target must not be empty.")
    if raw in (".", ".."):
        die(f"Refusing unsafe target: {raw}")
    if os.path.dirname(target) == target:
        die(f"Refusing unsafe target: {target}")
    home = os.path.expanduser("~")
    if home and home != "~" and same_path(target, normalize_path(home)):
        die(f"Refusing unsafe target: $HOME ({target})")
    source, repository = str(SOURCE_DIR), str(SCRIPT_DIR)
    if same_path(target, repository):
        die(f"Refusing target equal to repository root: {repository}")
    if same_path(target, source):
        die(f"Refusing target equal to plugin source directory: {source}")
    if is_inside(target, source):
        die(f"Refusing target inside plugin source directory: {target}")
    if is_inside(source, target):
        die(f"Refusing target that is an ancestor of the plugin source directory: {target}")


def remove_path(path: str) -> None:
    if os.path.islink(path) or os.path.isfile(path):
        os.unlink(path)
    elif os.path.isdir(path):
        shutil.rmtree(path)


# ----------------------------------------------------------------------------- packs


def load_pack_manifest() -> tuple[dict, dict[str, list[str]]]:
    try:
        data = json.loads(PACKS_FILE.read_text(encoding="utf-8"))
        packs = data["packs"]
        extra_assets = data.get("extra_assets", {})
        if not isinstance(extra_assets, dict) or not all(
            isinstance(key, str) and isinstance(val, list) and all(isinstance(p, str) for p in val)
            for key, val in extra_assets.items()
        ):
            raise ValueError("extra_assets must map skill names to asset path lists")
    except (OSError, ValueError, KeyError, TypeError) as error:
        die(f"Cannot read pack manifest {PACKS_FILE}: {error}")
    return packs, extra_assets


def load_packs() -> dict:
    return load_pack_manifest()[0]


def split_list(value: str | None) -> list[str]:
    return [item.strip() for item in (value or "").split(",") if item.strip()]


def always_packs(packs: dict) -> list[str]:
    always = [name for name, pack in packs.items() if pack.get("default") == "always"]
    return always if always else [next(iter(packs))]


def resolve_skills(packs: dict, pack_arg: str | None, include: list[str], exclude: list[str]) -> tuple[list[str], list[str]]:
    defaults = always_packs(packs)
    requested = split_list(pack_arg) or list(defaults)
    if "all" in requested:
        requested = list(packs)
    unknown = [name for name in requested if name not in packs]
    if unknown:
        die(f"Unknown pack(s): {', '.join(unknown)} (available: all, {', '.join(packs)})")
    chosen = list(dict.fromkeys([*defaults, *requested]))
    known = [skill for pack in packs.values() for skill in pack["skills"]]
    unknown = [name for name in (*include, *exclude) if name not in known]
    if unknown:
        die(f"Unknown skill(s): {', '.join(unknown)} (run --list-packs to see available skills)")
    if "setup" in known and "setup" in exclude:
        die("Refusing to exclude 'setup': every PSE install needs it to configure a repository.")
    selected = {skill for name in chosen for skill in packs[name]["skills"]}
    selected = (selected | set(include)) - set(exclude)
    if not selected:
        die("No skills selected after applying --exclude-skills.")
    return chosen, [skill for skill in known if skill in selected]


def list_packs(as_json: bool) -> None:
    packs = load_packs()
    if as_json:
        print(json.dumps({"packs": packs}, indent=2))
        return
    for name, pack in packs.items():
        print(f"{name} ({pack.get('default', 'opt-in')}): {', '.join(pack['skills'])}")
        if pack.get("description"):
            print(f"    {pack['description']}")


# ----------------------------------------------------------------------------- plugin layout


def is_plugin_install_dir(directory: str) -> bool:
    root = Path(directory)
    if (root / SOURCE_COMMIT_FILE).is_file():
        return True
    has_kit = (root / "kit/BANNED.md").is_file() or (PLUGIN_NAME == "pse" and (root / "BANNED.md").is_file())
    has_skills = (root / "skills").is_dir() and any((root / "skills").glob("*/SKILL.md"))
    has_manifest = False
    for host in (".claude-plugin", ".codex-plugin", ".antigravity-plugin"):
        manifest = root / host / "plugin.json"
        if manifest.is_file():
            try:
                data = json.loads(manifest.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                data = {}
            if isinstance(data, dict) and data.get("name") in (None, PLUGIN_NAME):
                has_manifest = True
                break
    return has_kit and has_skills and has_manifest


def payload_items() -> tuple[str, ...]:
    optional = tuple(item for item in OPTIONAL_PAYLOAD_ITEMS if (SOURCE_DIR / item).exists())
    return (*REQUIRED_PAYLOAD_ITEMS, *optional)


def shared_items() -> tuple[str, ...]:
    optional = tuple(item for item in OPTIONAL_SHARED_ITEMS if (SOURCE_DIR / item).exists())
    return (*REQUIRED_SHARED_ITEMS, *optional)


def install_plugin_symlink(target: str, force: bool, dry_run: bool) -> None:
    if os.path.islink(target):
        if not force:
            die(f"Target symlink already exists: {target} (pass --force to replace it)")
        if dry_run:
            say(f"[dry-run] Would unlink existing symlink: {target}")
            say(f"[dry-run] Would symlink {target} -> {SOURCE_DIR}")
            return
        os.unlink(target)
    elif os.path.exists(target):
        die(f"Target already exists and is not a symlink: {target} "
            "(refusing to replace a real file or directory in --symlink mode)")
    else:
        if dry_run:
            say(f"[dry-run] Would create parent directory: {os.path.dirname(target)}")
            say(f"[dry-run] Would symlink {target} -> {SOURCE_DIR}")
            return
        os.makedirs(os.path.dirname(target), exist_ok=True)
    try:
        os.symlink(SOURCE_DIR, target, target_is_directory=True)
    except OSError as error:
        die(f"Cannot create symlink {target}: {error}. On Windows, omit --symlink to copy instead.")
    say(f"Symlinked {DISPLAY_NAME} plugin: {target} -> {SOURCE_DIR}")


def install_plugin_copy(target: str, force: bool, dry_run: bool) -> None:
    existing: list[str] = []
    remove_symlink = False
    if os.path.islink(target):
        if not force:
            die(f"Target already exists as a symlink: {target} (pass --force to replace it)")
        remove_symlink = True
    elif os.path.exists(target) and not os.path.isdir(target):
        die(f"Target exists and is not a directory: {target}")
    elif os.path.isdir(target):
        entries = sorted(os.listdir(target))
        if entries:
            if not force:
                die(f"Target directory is not empty: {target} (pass --force to replace an existing {PLUGIN_NAME} install)")
            if not is_plugin_install_dir(target):
                die(f"Refusing --force on {target}: directory does not look like an existing {DISPLAY_NAME} installation")
            for name in entries:
                if name not in MANAGED_ITEMS:
                    die(f"Refusing --force on {target}: unexpected non-PSE entry '{name}' found")
                existing.append(os.path.join(target, name))

    if dry_run:
        if remove_symlink:
            say(f"[dry-run] Would unlink existing symlink: {target}")
        for entry in existing:
            say(f"[dry-run] Would replace managed entry: {entry}")
        say(f"[dry-run] Would copy {DISPLAY_NAME} payload from {SOURCE_DIR} to {target}")
        return

    if remove_symlink:
        os.unlink(target)
    for entry in existing:
        remove_path(entry)
    os.makedirs(target, exist_ok=True)
    for item in payload_items():
        copy_item(SOURCE_DIR / item, Path(target) / item)
    say(f"Installed {DISPLAY_NAME} plugin to {target}")
    say(f"Next: run `python3 {Path(target) / readiness_relpath()}`")


def copy_item(source: Path, destination: Path, ignore=IGNORED) -> None:
    if source.is_dir() and not source.is_symlink():
        shutil.copytree(source, destination, symlinks=True, ignore=ignore, dirs_exist_ok=True)
    else:
        shutil.copy2(source, destination, follow_symlinks=False)


# ----------------------------------------------------------------------------- flat layout


def installed_location(plugin_relative: str) -> str | None:
    """Map a plugin-relative POSIX path to its flat-layout location under the target."""
    parts = plugin_relative.split("/")
    if parts[0] == "skills":
        return None if len(parts) < 2 else "/".join([f"{PLUGIN_NAME}-{parts[1]}", *parts[2:]])
    return f"{SHARED_DIR}/{plugin_relative}"


def rewrite_links(text: str, source_relative: str) -> str:
    """Re-point relative Markdown links so they resolve from the file's flat-layout location."""
    source_dir = posixpath.dirname(source_relative)
    installed_dir = posixpath.dirname(installed_location(source_relative) or source_relative)

    def replace(match: re.Match) -> str:
        link = match.group(2)
        path, anchor = (link.split("#", 1) + [""])[:2]
        if not path or "://" in path or path.startswith(("/", "<", "mailto:")):
            return match.group(0)
        resolved = posixpath.normpath(posixpath.join(source_dir, path))
        location = None if resolved.startswith("..") else installed_location(resolved)
        if location is None:
            return match.group(0)
        new = posixpath.relpath(location, installed_dir) + ("/" if path.endswith("/") else "")
        return match.group(1) + new + ("#" + anchor if "#" in link else "") + match.group(3)

    return MD_LINK.sub(replace, text)


def rewrite_skill_text(text: str, skill: str) -> str:
    """Make a skill file name itself and any PSE skill references by their flat-layout folder names."""
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            front = re.sub(
                rf"(?m)^name:[ \t]*['\"]?{re.escape(skill)}['\"]?[ \t]*(?=\r?$)",
                f"name: {PLUGIN_NAME}-{skill}",
                text[:end],
                count=1,
            )
            text = front + text[end:]
    text = SKILL_REF.sub(r"\1-\2", text)
    text = re.sub(r"installed\s+plugin\s+root\s+holding\s+`skills/`", f"installed `{SHARED_DIR}` folder beside this skill", text)
    return text.replace("<plugin>", f"<{SHARED_DIR}>")


def rewrite_file(path: Path, transform) -> None:
    original = path.read_bytes().decode("utf-8")
    updated = transform(original)
    if updated != original:
        path.write_bytes(updated.encode("utf-8"))


def stage_flat(staging: Path, skills: list[str], extra_assets: dict[str, list[str]], manifest: dict) -> None:
    shared = staging / SHARED_DIR
    shared.mkdir()
    all_extra = {asset for paths in extra_assets.values() for asset in paths}
    wanted_extra = {asset for skill in skills for asset in extra_assets.get(skill, ())}
    skipped_paths = {(SOURCE_DIR / Path(asset)).resolve() for asset in (all_extra - wanted_extra)}

    def ignore(directory: str, names: list[str]) -> set[str]:
        ignored = set(IGNORED(directory, names))
        resolved_dir = Path(directory).resolve()
        for skipped in skipped_paths:
            if resolved_dir == skipped.parent:
                ignored.add(skipped.name)
        return ignored

    for item in shared_items():
        copy_item(SOURCE_DIR / item, shared / item, ignore=ignore)
    for path in shared.rglob("*.md"):
        if path.is_file() and not path.is_symlink():
            relative = path.relative_to(shared).as_posix()
            if relative.startswith("assets/workflow/"):
                continue
            rewrite_file(path, lambda text, relative=relative: SKILL_REF.sub(r"\1-\2", rewrite_links(text, relative)))

    for skill in skills:
        destination = staging / f"{PLUGIN_NAME}-{skill}"
        copy_item(SOURCE_DIR / "skills" / skill, destination)
        for path in destination.rglob("*"):
            if path.is_file() and not path.is_symlink() and path.suffix in (".md", ".yaml", ".yml"):
                relative = f"skills/{skill}/{path.relative_to(destination).as_posix()}"
                rewrite_file(path, lambda text, relative=relative, skill=skill: rewrite_skill_text(
                    rewrite_links(text, relative) if relative.endswith(".md") else text, skill))

    (shared / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


RETIRED_PSE_SKILLS = (
    "plot", "tikz", "flowsheet", "latex", "quarto", "beamer", "touying",
    "write", "prose", "zotero", "digitize",
)


def managed_name_pattern(all_skills: list[str] | None = None) -> re.Pattern[str]:
    names = ["shared", *(all_skills or ())]
    if PLUGIN_NAME == "pse":
        names.extend(RETIRED_PSE_SKILLS)
    alternatives = "|".join(re.escape(name) for name in dict.fromkeys(names))
    return re.compile(rf"^{re.escape(PLUGIN_NAME)}-(?:{alternatives})$")


def read_manifest(target: str, all_skills: list[str], force: bool) -> list[str] | None:
    path = os.path.join(target, SHARED_DIR, MANIFEST)
    if not os.path.isfile(path):
        return None
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        dirs = data["managed_dirs"]
        if data.get("layout") != "flat" or not all(isinstance(name, str) for name in dirs):
            raise ValueError("not a flat-layout manifest")
    except (OSError, ValueError, KeyError, TypeError) as error:
        if force:
            return None
        die(f"Cannot read install manifest {path}: {error} (pass --force to reinstall over it)")
    # Never let a manifest name anything outside this plugin's <plugin>-* children or touch sibling org plugins.
    allowed = managed_name_pattern(all_skills)
    return [name for name in dirs if allowed.fullmatch(name)]


def install_flat(target: str, args: argparse.Namespace) -> None:
    packs, extra_assets = load_pack_manifest()
    include, exclude = split_list(args.include_skills), split_list(args.exclude_skills)
    chosen_packs, skills = resolve_skills(packs, args.packs, include, exclude)
    all_skills = [skill for pack in packs.values() for skill in pack["skills"]]

    if os.path.islink(target) and not os.path.isdir(target):
        die(f"Target is a broken symlink: {target}")
    if os.path.isdir(target):
        target = os.path.realpath(target)
        check_safe_target(args.target, target)
    if os.path.exists(target) and not os.path.isdir(target):
        die(f"Target exists and is not a directory: {target}")

    owned = read_manifest(target, all_skills, args.force)
    wanted = [f"{PLUGIN_NAME}-{skill}" for skill in skills] + [SHARED_DIR]
    present = {name for name in wanted if os.path.lexists(os.path.join(target, name))}
    foreign = sorted(present - set(owned or ()))
    if foreign and not args.force:
        die(f"Refusing to overwrite folder(s) not recorded in {SHARED_DIR}/{MANIFEST}: {', '.join(foreign)} "
            "(pass --force to replace them)")
    stale = [name for name in (owned or ()) if name not in wanted and os.path.lexists(os.path.join(target, name))]

    manifest = {
        "schema_version": MANIFEST_SCHEMA, "plugin": PLUGIN_NAME, "layout": "flat", "packs": chosen_packs,
        "include_skills": include, "exclude_skills": exclude, "skills": skills, "managed_dirs": wanted,
    }
    if args.dry_run:
        for name in wanted:
            say(f"[dry-run] Would {'update' if name in present else 'add'} {os.path.join(target, name)}")
        for name in stale:
            say(f"[dry-run] Would remove {os.path.join(target, name)}")
        say(f"[dry-run] Would record {len(skills)} skill(s) in {os.path.join(target, SHARED_DIR, MANIFEST)}")
        return

    os.makedirs(target, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{PLUGIN_NAME}-install-", dir=target))
    try:
        stage_flat(staging, skills, extra_assets, manifest)
        for name in wanted:
            remove_path(os.path.join(target, name))
            os.replace(staging / name, os.path.join(target, name))
        for name in stale:
            remove_path(os.path.join(target, name))
    finally:
        shutil.rmtree(staging, ignore_errors=True)

    say(f"Installed {len(skills)} {DISPLAY_NAME} skill(s) ({', '.join(chosen_packs)}) to {target}")
    if stale:
        say(f"Removed: {', '.join(stale)}")
    say(f"Next: run `python3 {Path(target) / SHARED_DIR / readiness_relpath()}`")


# ----------------------------------------------------------------------------- CLI


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="install.py", description=USAGE_NOTES, formatter_class=argparse.RawDescriptionHelpFormatter,
        usage="install.py --target <dir> [--layout plugin|flat] [--copy | --symlink] [--packs <list>]\n"
              "                  [--include-skills <list>] [--exclude-skills <list>] [--force] [--dry-run]\n"
              "       install.py --list-packs [--json]",
    )
    parser.add_argument("--target", help="Destination directory: the plugin root (plugin) or a skills root (flat).")
    parser.add_argument("--layout", choices=("plugin", "flat"), default="plugin", help="Install layout (default: plugin).")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--copy", dest="mode", action="store_const", const="copy", help="Copy the payload (default).")
    mode.add_argument("--symlink", dest="mode", action="store_const", const="symlink",
                      help="Plugin layout only: symlink --target to plugin/.")
    parser.add_argument("--packs", help="Flat layout: comma-separated packs, or 'all' (always-on packs are always included).")
    parser.add_argument("--include-skills", help="Flat layout: comma-separated skills to add to the packs.")
    parser.add_argument("--exclude-skills", help="Flat layout: comma-separated skills to drop (never 'setup').")
    parser.add_argument("--force", action="store_true",
                        help=f"Replace an existing symlink or {PLUGIN_NAME} install; refuses targets with unrelated files.")
    parser.add_argument("--dry-run", action="store_true", help="Print planned actions without changing the filesystem.")
    parser.add_argument("--list-packs", action="store_true", help="Print packs and their skills, then exit.")
    parser.add_argument("--json", action="store_true", help="With --list-packs: print machine-readable JSON.")
    parser.set_defaults(mode="copy")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        if args.list_packs:
            list_packs(args.json)
            return 0
        if args.target is None:
            die("Missing required --target <dir> option (run with --help for usage).")
        if not (SOURCE_DIR / "skills").is_dir() or not (SOURCE_DIR / "references").is_dir():
            die(f"Plugin source payload not found at {SOURCE_DIR}")
        load_plugin_name()
        if args.layout == "plugin" and (args.packs or args.include_skills or args.exclude_skills):
            die("--packs, --include-skills, and --exclude-skills require --layout flat.")
        if args.layout == "flat" and args.mode == "symlink":
            die("--symlink is not supported with --layout flat: flat installs rewrite SKILL.md names and links.")
        target = normalize_path(args.target)
        check_safe_target(args.target, target)
        if args.layout == "flat":
            install_flat(target, args)
        elif args.mode == "symlink":
            install_plugin_symlink(target, args.force, args.dry_run)
        else:
            install_plugin_copy(target, args.force, args.dry_run)
    except InstallError as error:
        print(f"install.py: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
