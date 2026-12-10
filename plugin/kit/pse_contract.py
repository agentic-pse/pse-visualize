"""Shared cross-plugin PSE records discovery, glossary reading, and bibliography checks."""

from __future__ import annotations

from pathlib import Path
import re
from typing import TypedDict


CONTEXT = Path("docs/pse/CONTEXT.md")
LEGACY_CONTEXT = Path("docs/scientific/CONTEXT.md")
CONTEXT_PATHS = (CONTEXT, LEGACY_CONTEXT)  # canonical first; repositories set up before the rename keep working
RECORDS, LEGACY_RECORDS = CONTEXT.parent, LEGACY_CONTEXT.parent
ROLE_VALUES = {"analysis", "tool", "hybrid"}
ROLE_DECLARATION = re.compile(r"(?im)^[ \t]*repository[ \t]+role[ \t]*:[ \t]*([^\r\n]*?)[ \t]*$")
LEGACY_DECLARATION = re.compile(r"(?im)^[ \t]*default[ \t]+deliverable[ \t]*:[ \t]*([^\r\n]*?)[ \t]*$")
DECLARATION_LINE = re.compile(
    r"(?im)^[ \t]*(?:repository[ \t]+role|default[ \t]+deliverable)"
    r"[ \t]*:[ \t]*[^\r\n]*(?:\r?\n|$)"
)
BIB_EXPORT_DECLARATION = re.compile(
    r"(?im)^[ \t]*(?:[-*][ \t]+)?`?bibliography[ \t]+export[ \t]*:[ \t]*([^\r\n]*?)[ \t]*$"
)


class RoleState(TypedDict):
    role: str | None
    roles: list[str]
    legacy: list[str]


def role_state(text: str) -> RoleState:
    roles = [match.group(1) for match in ROLE_DECLARATION.finditer(text)]
    legacy = [match.group(1) for match in LEGACY_DECLARATION.finditer(text)]
    role = roles[0] if len(roles) == 1 and roles[0] in ROLE_VALUES and not legacy else None
    return {"role": role, "roles": roles, "legacy": legacy}


def repository_role(context: Path) -> str | None:
    """Return the sole confirmed repository role, or None if unresolved."""
    return role_state(context.read_text(encoding="utf-8"))["role"]


def find_records_dir(root: Path) -> Path:
    """The repository-relative records directory: `docs/pse`, else a legacy `docs/scientific`, else `docs/pse`."""
    for context in CONTEXT_PATHS:
        if (root / context).is_file():
            return context.parent
    return next((records for records in (RECORDS, LEGACY_RECORDS) if (root / records).is_dir()), RECORDS)


def context_root(context: Path) -> Path:
    """The project root owning a context file found by `nearest_context`."""
    match = next((item for item in CONTEXT_PATHS if context.as_posix().endswith("/" + item.as_posix())), CONTEXT)
    return context.parents[len(match.parts) - 1]


def nearest_context(start: Path, boundary: Path) -> Path | None:
    """Return the nearest PSE context at or above start, stopping at boundary."""
    start = start.resolve()
    boundary = boundary.resolve()
    try:
        start.relative_to(boundary)
    except ValueError:
        return None
    for directory in (start, *start.parents):
        for context in CONTEXT_PATHS:
            if (directory / context).is_file():
                return directory / context
        if directory == boundary:
            break
    return None


def declaration_pattern(key: str) -> re.Pattern:
    """One whole `<key>: <value>` line, its value in group 1."""
    words = r"[ \t]+".join(map(re.escape, key.split()))
    return re.compile(r"(?im)^[ \t]*" + words + r"[ \t]*:[ \t]*([^\r\n]*?)[ \t]*(?:\r?\n|\Z)")


def declared_value(text: str, key: str) -> str | None:
    """The value of the last `<key>: <value>` line in CONTEXT.md, or None when undeclared."""
    values = [value.strip().strip("`") for value in declaration_pattern(key).findall(text)]
    return values[-1].casefold() if values and values[-1] else None


def bibliography_is_current(source: Path, destination: Path) -> bool:
    """Return True when destination exists and is byte-equal to the Better BibTeX export source."""
    resolved_source = source.expanduser().resolve()
    resolved_destination = destination.expanduser().resolve()
    if not resolved_source.is_file():
        raise ValueError(f"Better BibTeX export does not exist: {resolved_source}")
    if resolved_source.suffix.casefold() != ".bib" or resolved_destination.suffix.casefold() != ".bib":
        raise ValueError("source and destination must be .bib files")
    if resolved_source == resolved_destination:
        raise ValueError("source and destination must differ")
    return resolved_destination.is_file() and resolved_destination.read_bytes() == resolved_source.read_bytes()


def glossary_paths(root: Path) -> list[Path]:
    """Read the root vocabulary and every local glossary linked by its map."""
    root = root.resolve()
    paths = [root / "GLOSSARY.md"] if (root / "GLOSSARY.md").is_file() else []
    mapping = root / "GLOSSARY-MAP.md"
    if mapping.is_file():
        for link in re.findall(r"\[[^\]]+\]\(([^)]+)\)", mapping.read_text(encoding="utf-8")):
            path = root / link
            if path.name != "GLOSSARY.md":
                continue
            if not path.resolve().is_relative_to(root):
                raise ValueError(f"glossary path escapes the repository: {link}")
            if not path.is_file():
                continue
            if path not in paths:
                paths.append(path)
    return paths


def split_scope(value: str, default: str = "*") -> list[str]:
    return [part.strip().strip("`") for part in value.split(";") if part.strip()] or [default]


def split_table_row(line: str) -> list[str]:
    text = line.strip()
    text = text[1:] if text.startswith("|") else text
    text = text[:-1] if text.endswith("|") and not text.endswith(r"\|") else text
    return [cell.strip().replace(r"\|", "|") for cell in re.split(r"(?<!\\)\|", text)]


def markdown_tables(text: str) -> list[dict]:
    """Keep original row text and positions so migration removes only selected rows."""
    lines = text.splitlines(keepends=True)
    tables = []
    section = ""
    heading = None
    fence = None
    index = 0
    while index < len(lines) - 1:
        marker = re.match(r"^\s*(`{3,}|~{3,})", lines[index])
        if marker:
            fence = None if fence == marker[1][0] else (fence or marker[1][0])
        if marker or fence:
            index += 1
            continue
        if match := re.match(r"^## ([^\n]+)", lines[index]):
            section, heading = match[1].strip(), index
        elif lines[index].startswith("# "):
            section, heading = "", None
        if (lines[index].lstrip().startswith("|") and lines[index + 1].lstrip().startswith("|")
                and all(re.fullmatch(r":?-+:?", cell) for cell in split_table_row(lines[index + 1]))):
            table = {"section": section, "heading": heading, "start": index,
                     "headers": split_table_row(lines[index]), "raw_header": "".join(lines[index:index + 2]), "rows": []}
            index += 2
            while index < len(lines) and lines[index].lstrip().startswith("|"):
                table["rows"].append({"index": index, "text": lines[index], "cells": split_table_row(lines[index])})
                index += 1
            tables.append(table)
        else:
            index += 1
    return tables


def glossary_entries(text: str, locator: str, default_scope: str = "*") -> list[dict]:
    """Read Language entries with zero-based, end-exclusive line spans."""
    lines = text.splitlines()
    entries = []
    current = None
    language = False
    for number, line in enumerate(lines, 1):
        heading = re.match(r"^#{1,6} ", line)
        match = re.match(r"^\*\*(.+?)\*\*:\s*(.*)$", line) if language else None
        if current is not None and (heading or match):
            current["span"][1] = number - 1
        if heading:
            if len(heading[0].strip()) <= 2:
                language = line.strip() == "## Language"
            current = None
        elif match:
            current = {"term": match[1], "meaning": match[2], "avoid": [], "span": [number - 1, len(lines)],
                       "source": "sourceless", "scope": [default_scope], "locator": f"{locator}:{number}"}
            entries.append(current)
        elif current is not None:
            if line.startswith("_Avoid_:"):
                current["avoid"].extend(term.strip() for term in line.split(":", 1)[1].split(",") if term.strip())
            elif line.startswith("Source:"):
                current["source"] = line.split(":", 1)[1].strip() or "sourceless"
            elif line.startswith("Scope:"):
                current["scope"] = split_scope(line.split(":", 1)[1], default_scope)
            elif line.strip():
                current["meaning"] = (current["meaning"] + " " + line.strip()).strip()
    return entries


def has_source(entry: dict) -> bool:
    source = entry["source"].casefold()
    return bool(entry["meaning"] and source and not source.startswith("sourceless")
                and source not in {"none", "unknown", "-", "n/a"} and set(source) - {"-", ":"})


def read_glossaries(root: Path) -> list[dict]:
    root = root.resolve()
    entries = []
    for path in glossary_paths(root):
        path = path.resolve()  # a map link may contain `..`; scopes are repository-relative
        default_scope = "*" if path.parent == root else f"{path.parent.relative_to(root).as_posix()}/*"
        entries.extend(glossary_entries(path.read_text(encoding="utf-8"), str(path), default_scope))
    return entries
