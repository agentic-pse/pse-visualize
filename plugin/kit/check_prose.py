#!/usr/bin/env python3
"""Check scoped terminology and report advisory manuscript findings."""

from __future__ import annotations

import ast
import json
import zipfile
from xml.etree import ElementTree as ET
import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from bisect import bisect_right
import shutil
import subprocess
import tempfile
import fnmatch
from pathlib import Path
import re
import sys
import tomllib

_KIT_DIR = Path(__file__).resolve().parent
if str(_KIT_DIR) not in sys.path:
    sys.path.insert(0, str(_KIT_DIR))

from pse_contract import find_records_dir, glossary_paths, has_source, markdown_tables, read_glossaries, split_scope

from manuscript_text import (
    BACK_MATTER, DECLARATION, INCLUDE, RUN_IN_BACK_MATTER, SECTION, TABULAR,
    group, hide, options, prepare_tex, tex_events, tex_sources, tex_visible, typst_markup, without_code,
)

TEXT_SUFFIXES = {".json", ".md", ".qmd", ".tex", ".toml", ".typ", ".yaml", ".yml"}
# Plain text (extracted PDF text) is scanned only when named: directories hold requirements and log files.
EXPLICIT_SUFFIXES = {".txt"}
PRECISE_PHRASES = {"schema": ["schema version"],
                   "context": ["hashed context files", "known context"]}
BANNED = Path(__file__).with_name("BANNED.md")
if not BANNED.is_file():
    BANNED = Path(__file__).with_name("pse-BANNED.md")
FIELDS = ("Avoid", "Prefer", "Meaning", "Scope", "Exceptions", "Evidence")
# BANNED.md retains regression for fitting: a statistical qualifier before it or a
# fitted quantity after it marks that sense, unless a software test noun follows.
FITTING_BEFORE = re.compile(
    r"(?:statistical|parameters?|joint|coupled|linear|nonlinear|non-linear|least-squares"
    r"|weighted|orthogonal|ridge|bayesian|logistic|polynomial|multivariate|simultaneous)[\s-]+$", re.I)
FITTING_AFTER = re.compile(
    r"[\s-]+(?:parameters?|coefficients?|models?|fits?|analys[ie]s|estimation|estimates?|objectives?"
    r"|targets?|weights?|residuals?|figures?|campaigns?|stud(?:y|ies)|designs?|coordinates?|data"
    r"|observations?|based|against|onto)\b", re.I)
SOFTWARE_AFTER = re.compile(r"[\s-]+(?:tests?|suites?|checks?)\b", re.I)
# A sentence that names fitted data or quantities, and no software object, uses the fitting sense.
FITTING_SENTENCE = re.compile(
    r"\b(?:parameters?|coefficients?|constants?|data|fit(?:s|ted|ting)?|residuals?|least[- ]squares|measurements?"
    r"|observations?|experiments?|experimental|isotherms?|correlations?|R\s*\^?\s*2|R²)\b", re.I)
SOFTWARE_SENTENCE = re.compile(
    r"\b(?:tests?|suites?|checks?|CI|commits?|refactor\w*|bugs?|builds?|releases?|code|software|versions?"
    r"|patch(?:es|ed)?|parsers?|parsing|merg(?:e|ed|es|ing)|scripts?|tools?|export(?:s|ed|ing)?)\b"
    r"|\bafter\s+(?:the|an?)\s+update\b", re.I)
# A process route is a domain object, not a returned route.
PROCESS_ROUTE = re.compile(
    r"\b(?:process|synthesis|synthetic|reaction|production|separation|manufacturing|catalytic|purification"
    r"|recovery|recycle|conversion|processing|chemical|biochemical|electrochemical|thermochemical"
    r"|hydrometallurgical|pyrometallurgical|extractive|membrane|adsorption|absorption|distillation"
    r"|crystallization|evaporation|leaching|Haber(?:-{1,2}|–)Bosch|Fischer(?:-{1,2}|–)Tropsch|Solvay|Ostwald"
    r"|Hall(?:-{1,2}|–)H[eé]roult|\w+-based)[\s-]+$",
    re.I)
# Robustness to a named perturbation states its failure case; robust control and estimation are domain terms.
ROBUST_SCOPED = re.compile(
    r"[\s-]+(?:to|against|under|with\s+respect\s+to)\s+"
    r"(?!(?:(?:all|any)\s+)?(?:everything|anything|all|failures?|errors?|issues?|problems?|changes?)(?=\s*(?:$|[.,;:\)\]\n])))"
    r"|[\s-]+(?:optimi[sz]ation|control(?:lers?|s)?|MPC|estimat(?:ion|ors?)|statistics|regression|stability"
    r"|design|analysis|margins?)\b", re.I)
DIAGNOSTIC_BEFORE = re.compile(
    r"\b(?:solver|termination|convergence|exit|return|optimization|optimisation|integration|iteration|diagnostic|numerical|primal|dual)[\s-]+$",
    re.I,
)


def text_files(paths: list[Path]):
    for path in paths:
        if path.is_file() and path.suffix.lower() in TEXT_SUFFIXES | EXPLICIT_SUFFIXES:
            yield path
        elif path.is_dir():
            yield from (
                item
                for item in path.rglob("*")
                if item.is_file() and item.suffix.lower() in TEXT_SUFFIXES
            )


def phrase_pattern(phrase: str) -> re.Pattern[str]:
    return re.compile(rf"(?<!\w){re.escape(phrase)}(?!\w)", re.IGNORECASE)


# Verb uses of these words are decorative; the noun harness (test, wiring) and leverage in statistics or mechanics stay clean.
_VERB_DETERMINER = r"(?:the|an?|its|their|our|these|this|that|such|existing|prior|available)"
# Singular determiners cannot precede the verb `harnesses`; noun modifiers and quantifiers can precede either form.
_HARNESS_NOUN_AFTER = "".join(rf"(?<!\b{word} )" for word in (
    "test wiring safety evaluation benchmark cable spare sensor wire electrical power two three four multiple several the our"
).split()) + r"(?<!\d )"
_HARNESS_SINGULAR_AFTER = "".join(rf"(?<!\b{word} )" for word in "a an this that each".split())
_BEAT_NOUN_AFTER = "".join(rf"(?<!\b{word} )" for word in "the a an this that each every one per heart".split())
_BEAT_TARGET = (r"(?:(?:the|all|any|both|existing|prior|current|previous|other|competing|conventional|standard"
                r"|published|leading|best|several|some|most|many|\d+|two|three)\s+)*(?:baselines?|priors?|existing|conventional"
                r"|benchmarks?|state[- ]of[- ]the[- ]art|SOTA|models?|methods?|approach(?:es)?|correlations?|solvers?|algorithms?"
                r"|alternatives?|competitors?|techniques?|heuristics?|work)\b")
WRITING_TELL_PATTERNS = {
    "unlock": r"\bunlock(?:s|ed|ing)?\b",
    "harness": r"\bharness(?:ed|ing)\b|" + _HARNESS_NOUN_AFTER
                + r"(?:\bharnesses\b|" + _HARNESS_SINGULAR_AFTER + r"\bharness\b)",
    "empower": r"\bempower(?:s|ed|ing)?\b",
    "leverage": r"\bleverag(?:es|ed|ing)\b|\b(?:to|we|can|could|will|would|may|might|must|should)\s+leverage\b"
                r"|\bleverage\s+" + _VERB_DETERMINER + r"\b",
    "powered by": r"\bpowered\s+by\b",
    "powers": r"\bpowers\s+(?:the|our|your|its|their|every|all|this|these|everything|an?)\b",
    "beating": r"\bbeat(?:s|ing)\s+" + _BEAT_TARGET + r"|" + _BEAT_NOUN_AFTER + r"(?<=\w\s)beat\s+" + _BEAT_TARGET,  # a sentence-initial "Beat" is a noun modifier
    "levers": r"\blevers\b",
    "delve": r"\bdelv(?:e|es|ed|ing)\s+into\b",
    "a rich tapestry of": r"\b(?:a rich|an intricate|a complex)\s+tapestry of\b",
    "ever-evolving landscape": r"\b(?:ever[- ](?:evolving|changing)|rapidly evolving)\s+landscape\b",
    "plays a pivotal role": r"\bplay(?:s|ed|ing)?\s+a\s+(?:pivotal|crucial|key)\s+role\b",
    "underscores the importance of": r"\bunderscor(?:e|es|ed|ing)\s+the importance of\b",
    "sheds light on": r"\bshed(?:s|ding)?\s+light on\b",
    "paves the way": r"\bpav(?:e|es|ed|ing)\s+the way\b",
    "cutting-edge": r"\bcutting[- ]edge\s+(?:(?:approach|method|solution|technique)s?|research|technolog(?:y|ies))\b",
    "significant": r"\bsignificant\s+(?:increase|decrease|difference|improvement|reduction)s?\b",
    "significantly": r"\bsignificantly\s+(?:higher|lower|greater|smaller|faster|slower|"
                     r"better|worse|increased|decreased|improved|reduced)\b",
    "Here is a revised version": r"\bhere(?:[’']s|\s+is)\s+(?:a|the)\s+"
                                 r"(?:revised|improved|rewritten)\s+(?:version|draft)\b",
    "may potentially": r"\b(?:may|might|could)\s+(?:potentially|possibly|perhaps|conceivably)\b",
    "not only … but also": r"\bnot\s+only\s+[^.!?;:\n]+?\s+but\s+also\b",
}
# A literal sense is read from the words next to the tell, never from the rest of the sentence:
# (before, after) patterns match the text ending right before it and starting right after it.
_NEVER = re.compile(r"(?!)")
_POWER_SOURCE = (r"(?:electric\w*|steam|solar|sun\w*|wind|grid|nuclear|hydro\w*|batter(?:y|ies)|heat\w*|fuel\w*|gas|diesel|turbines?|motors?|engines?"
                 r"|mechanical|compress\w*|combustion|photovoltaic|PV|generators?|pumps?|reactors?|thermal|waste|renewable)")
_LOCK_PART = r"(?:interlocks?|latch(?:es)?|doors?|valves?|gates?|mutex(?:es)?|lockfiles?|(?:pad)?locks?|hatch(?:es)?|cabinets?)"
# A mechanical lever is followed by its own verb, never across a clause connector (that, which, to, for, and, or).
_LEVER_ACTION = r"(?:(?:in|on|of)\s+(?:the\s+)?\w+\s+)?(?:actuat|pivot|clamp|open|close|lock|release|engage|shift|lift|pull|push|control)\w*"
TELL_LITERAL = {
    "unlock": (re.compile(rf"\b{_LOCK_PART}\s+(?:(?:is|are|was|were|be|been|gets?)\s+)?$", re.I),
               re.compile(rf"\s+(?:(?:the|an?|its|this|that|each|every)\s+)?(?:\w+\s+)?{_LOCK_PART}\b", re.I)),
    "powered by": (_NEVER, re.compile(rf"\s*(?:(?!(?:and|or|but|that|which)\b)[\w.-]+\s+){{0,3}}?{_POWER_SOURCE}\b", re.I)),
    "powers": (re.compile(rf"\b{_POWER_SOURCE}\s+$", re.I), _NEVER),
    "levers": (re.compile(r"\b(?:mechanical|brake|clutch|gear|hand|foot|linkage)\s+$", re.I),
               re.compile(rf"\s+{_LEVER_ACTION}\b", re.I)),
}
TRANSITIONS = {"Moreover", "Furthermore", "Additionally"}
SENTENCE_START = re.compile(r"(?:^\s*(?:[-*+]\s+|\d+\.\s+)?|[.!?][”’\"')\]]*\s+)\Z")
STATISTICAL_EVIDENCE = re.compile(
    r"\b(?:p\s*(?:[=<>≤≥]\s*(?:0?\.\d|\d(?:\.\d+)?\s*(?:[eE]-|(?:×|x|\\times)\s*10))|-values?\b)|"
    r"confidence interval|credible interval|permutation test|likelihood[- ]ratio test|"
    r"statistically|statistical significance|significance level|"
    r"anova|mann[–-]whitney|wilcoxon|kruskal[–-]wallis|chi[ -]square|"
    r"[tfz][ -]test|fisher['’]s exact test|(?:CI|CrI)\s*[\[(])",
    re.I,
)


def validate_rule(entry: dict, source: str) -> dict:
    missing = [field for field in FIELDS if field not in entry]
    if missing:
        raise ValueError(f"{source}: missing field(s): {', '.join(missing)}")
    for field in ("Avoid", "Prefer", "Meaning", "Evidence"):
        if not isinstance(entry[field], str) or not entry[field].strip():
            raise ValueError(f"{source}: {field} must be a nonempty string")
    for field in ("Scope", "Exceptions"):
        if not isinstance(entry[field], list) or not all(
            isinstance(value, str) and value.strip() for value in entry[field]
        ):
            raise ValueError(f"{source}: {field} must be a string array")
    if not entry["Scope"]:
        raise ValueError(f"{source}: Scope must contain at least one path glob")
    return entry | {"source": source}


def load_personal_rules(path: Path) -> list[dict]:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    entries = data.get("terminology", [])
    if not isinstance(entries, list):
        raise ValueError(f"{path}: terminology must be an array of tables")
    return [
        validate_rule(entry, f"{path}:terminology[{index}]")
        for index, entry in enumerate(entries, 1)
    ]


def project_rules(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    rules = []
    for table in markdown_tables(path.read_text(encoding="utf-8")):
        if table["section"] != "Prose avoid rules":
            continue
        for row in table["rows"]:
            if len(row["cells"]) != len(table["headers"]):
                raise ValueError(f"{path}:{row['index'] + 1}: row does not match its table headings")
            names = {field.casefold(): field for field in FIELDS}
            entry = {names.get(header.casefold(), header): cell for header, cell in zip(table["headers"], row["cells"])}
            for field in ("Avoid", "Prefer"):
                if field in entry:
                    entry[field] = entry[field].strip("`")
            entry["Scope"] = split_scope(entry.get("Scope", ""))
            entry["Exceptions"] = [part.strip().strip("`") for part in entry.get("Exceptions", "").split(";") if part.strip()]
            entry["Evidence"] = entry.get("Evidence") or "sourceless"
            rules.append(validate_rule(entry, f"{path}:{row['index'] + 1}"))
    return rules


def glossary_rules(entries: list[dict]) -> list[dict]:
    return [{"Avoid": term, "Prefer": entry["term"], "Meaning": entry["meaning"],
             "Scope": entry["scope"], "Exceptions": [], "Evidence": entry["source"],
             "source": entry["locator"]}
            for entry in entries for term in entry["avoid"]]


def reject_conflicts(rules: list[dict]) -> None:
    """Check rules that actually overlap at the file being inspected."""
    for index, first in enumerate(rules):
        for second in rules[index + 1 :]:
            if (
                first["Avoid"].casefold() == second["Avoid"].casefold()
                and (first["Prefer"].casefold() != second["Prefer"].casefold()
                     or {value.casefold() for value in first["Exceptions"]}
                     != {value.casefold() for value in second["Exceptions"]})
            ):
                raise ValueError(
                    f"terminology conflict for {first['Avoid']!r}: "
                    f"{first['source']} and {second['source']}"
                )


def relative_path(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def occurrence_is_excepted(line: str, start: int, end: int, exceptions: list[str]) -> bool:
    return any(
        match.start() <= start and end <= match.end()
        for exception in exceptions
        for match in phrase_pattern(exception).finditer(line)
    )


def banned_rules(path: Path = BANNED) -> list[dict]:
    """Read the maintained rows, retaining qualifiers instead of banning substrings."""
    rules = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.startswith("| "):
            continue
        cells = line.strip("|").split("|")
        qualifier = cells[0].strip()
        advisory = qualifier.endswith(" (advisory)")
        if not advisory and not qualifier.startswith(("`", "a `")):
            continue
        if len(cells) != 2:
            raise ValueError(f"{path}:{number}: invalid banned-language row")
        terms = re.findall(r"`([^`]+)`", qualifier)
        for term in terms:
            rules.append({"Avoid": term, "Prefer": cells[1].strip(),
                          "qualifier": qualifier, "advisory": advisory, "source": f"{path}:{number}"})
    if not rules:
        raise ValueError(f"{path}: no banned-language rows")
    return rules


def mask_quotes(line):
    line = re.sub(r'"[^"\n]*"|“[^”\n]*”', lambda m: " " * len(m[0]), line)
    return re.sub(r"(?<!\w)'[^'\n]+'(?!\w)|‘[^’\n]*’", lambda m: " " * len(m[0]), line)


def prose_lines(text: str, *, hide_code: bool = False, plain: bool = False):
    """Plain text (`.txt`, extracted PDF) has no markup: only quoted passages are masked."""
    fence = None
    if plain:
        for number, line in enumerate(text.splitlines(), 1):
            yield number, mask_quotes(line)
        return
    if hide_code:
        text = hide(r"<!--.*?-->", text, re.S)
    for number, line in enumerate(text.splitlines(), 1):
        marker = re.match(r"^\s*(`{3,}|~{3,})", line)
        if marker:
            if fence is None:
                fence = marker[1][0]
            elif marker[1][0] == fence:
                fence = None
            continue
        if fence or line.lstrip().startswith((">", "%")):
            continue
        # Preserve positions so diagnostics refer to the original line.
        # Mask inline code spans first so quotes or links inside code do not hide surrounding prose.
        # Link targets are filenames or URLs; the link text stays checked.
        line = hide(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)", line)
        line = re.sub(r"(\]\()([^)]*)", lambda m: m[1] + " " * len(m[2]), line)
        line = re.sub(r"^(\s{0,3}\[(?!\^)[^\]]+\]:)(.*)", lambda m: m[1] + " " * len(m[2]), line)
        yield number, mask_quotes(line)


def violations(paths: list[Path], *, rules: list[dict] | None = None,
               forbidden: list[str] = (), root: Path | None = None,
               sources=None, expansions=None, changed=None,
               advisories: list[Finding] | None = None, shown_as=None) -> list[str]:
    root = root or Path.cwd()
    shown_as = shown_as or {}
    entries = read_glossaries(root)
    scientific_context = root / find_records_dir(root) / "CONTEXT.md"
    rules = glossary_rules(entries) + project_rules(scientific_context) + (rules or [])
    banned = banned_rules()
    global_rules = [rule for rule in banned if not rule["advisory"]] + [
        {"Avoid": term, "Prefer": "precise scientific language", "qualifier": "", "source": "--forbid"}
        for term in forbidden
    ]
    writing_rules = []
    if advisories is not None:
        for rule in banned:
            if rule["advisory"]:
                term = rule["Avoid"]
                regex = WRITING_TELL_PATTERNS.get(term)
                pattern = re.compile(regex, re.I) if regex else phrase_pattern(term)
                writing_rules.append((term, pattern, rule["Prefer"]))
    failures = []
    # Vocabulary records configure the check; their term and avoid lists are not prose.
    rule_files = {path.resolve() for path in glossary_paths(root)} | {BANNED.resolve(), (root / "GLOSSARY-MAP.md").resolve()}
    for path in text_files(paths):
        if path.resolve() in rule_files:
            continue
        relative = relative_path(shown_as.get(path, path), root)  # an extracted PDF is scoped as the PDF
        exceptions = [entry["term"] for entry in entries if has_source(entry)
                      and any(fnmatch.fnmatchcase(relative, scope) for scope in entry["scope"])]
        active = [r for r in rules if any(fnmatch.fnmatchcase(relative, s) for s in r["Scope"])]
        reject_conflicts(active)
        text = path.read_text(encoding="utf-8")
        original_lines = text.splitlines()
        suffix = path.suffix.lower()
        if suffix == ".tex":
            if sources is None:
                prepared, macros = prepare_tex(text)
            else:
                resolved = path.resolve()
                prepared, macros = sources[resolved][0], expansions[resolved]
            prepared = without_declarations(prepared, suffix)
            checked = tex_visible(prepared, macros, math=True)
        elif suffix == ".typ":
            checked = typst_markup(text)
        else:
            checked = without_declarations(text, suffix)
        lines = dict(prose_lines(checked, plain=suffix == ".txt"))
        writing_lines = {}
        if writing_rules and suffix in {".md", ".qmd", ".tex", ".typ", ".txt"}:
            writing_text = tex_visible(prepared, macros, math=True, hide_literals=True) if suffix == ".tex" else checked
            writing_lines = dict(prose_lines(writing_text, hide_code=True, plain=suffix == ".txt"))
        if path.resolve() == scientific_context.resolve():
            for table in markdown_tables(text):
                if table["section"] == "Prose avoid rules":
                    for row in table["rows"]:
                        lines.pop(row["index"] + 1, None)
                        writing_lines.pop(row["index"] + 1, None)
        for number, line in lines.items():
            if changed is not None and not changed(path, number, number):
                continue
            for rule in global_rules + active:
                term = rule["Avoid"]
                for match in phrase_pattern(term).finditer(line):
                    if occurrence_is_excepted(
                        line, match.start(), match.end(),
                        exceptions + rule.get("Exceptions", []) + PRECISE_PHRASES.get(term, []),
                    ):
                        continue
                    tail = line[match.end():]
                    if re.match(r"`?\s*(?:means\b|:\s*\S)", tail, re.I):
                        continue
                    qualifier = rule.get("qualifier", "")
                    if "scientific result" in qualifier:
                        if not re.search(r"\b(result|success|passed|complete)\b", line, re.I):
                            continue
                        if term in {"flag", "status"} and DIAGNOSTIC_BEFORE.search(line[:match.start()]):
                            continue
                        if term == "route" and PROCESS_ROUTE.search(line[:match.start()]):
                            continue
                    if term == "context" and re.search(r"(?:scientific|repository|task)\s+$", line[:match.start()], re.I):
                        continue
                    if term == "pipeline" and re.search(r"data\s+$", line[:match.start()], re.I):
                        continue
                    if term.startswith("regress"):
                        before = lines.get(number - 1, "") + " " + line[:match.start()]
                        after = tail + " " + lines.get(number + 1, "")
                        if not SOFTWARE_AFTER.match(after) and (
                            FITTING_BEFORE.search(before) or FITTING_AFTER.match(after)
                        ):
                            continue
                        sentence = (SENTENCE_END.split(before)[-1] + match[0]
                                    + SENTENCE_END.split(after, maxsplit=1)[0])
                        if FITTING_SENTENCE.search(sentence) and not SOFTWARE_SENTENCE.search(sentence):
                            continue
                    if term.startswith("robust") and ROBUST_SCOPED.match(tail):
                        continue
                    failures.append(f"{path}:{number}: avoid {term!r} → {rule['Prefer']} ({rule['source']}): {original_lines[number - 1]}")
        if advisories is not None:
            advisories.extend(writing_tells(path, writing_lines, writing_rules, exceptions, changed))
    return failures


def writing_tells(path, lines, rules, exceptions, changed):
    for number, line in lines.items():
        if changed is not None and not changed(path, number, number):
            continue
        # Join the next line so a soft wrap cannot split a phrase; report only matches that start here.
        text = line + " " + lines.get(number + 1, "")
        for term, pattern, prefer in rules:
            for match in pattern.finditer(text):
                if match.start() >= len(line) or occurrence_is_excepted(text, match.start(), match.end(), exceptions):
                    continue
                if term in TRANSITIONS:
                    before = line[:match.start()]
                    if not before.strip():  # at a line start, the previous line must end a sentence
                        before = lines.get(number - 1, "") + " " + before
                    if not (match[0] == term and SENTENCE_START.search(before)):
                        continue
                if term in TELL_LITERAL:
                    before = lines.get(number - 1, "") + " " + text[:match.start()]
                    after = text[match.end():] + " " + lines.get(number + 2, "")
                    literal_before, literal_after = TELL_LITERAL[term]
                    if (literal_before.search(SENTENCE_END.split(before)[-1])
                            or literal_after.match(SENTENCE_END.split(after, maxsplit=1)[0])):
                        continue
                if term in {"significant", "significantly"}:
                    before = lines.get(number - 1, "") + " " + text[:match.start()]
                    after = text[match.end():] + " " + lines.get(number + 2, "")
                    # The test may be reported in the same sentence or the next one.
                    nearby = SENTENCE_END.split(before)[-1] + match[0] + " ".join(SENTENCE_END.split(after, maxsplit=2)[:2])
                    if STATISTICAL_EVIDENCE.search(nearby):
                        continue
                yield Finding(path, str(number), "writing-tell",
                              f"writing tell {match[0]!r}: {prefer} (BANNED.md)")


IDENTIFIER_SUFFIXES = {".md", ".qmd", ".tex", ".typ", ".py", ".pptx"}
IDENTIFIERS = {
    "issue/PR": r"(?i:\b(?:issue|pr)\s*#?\s*\d+\b)",
    "run/fit label": r"(?<![\w/])(?:F|A)\d+(?:[-–](?:[FA])?\d+)?(?![\w/])",
    "hash": r"(?i:\b(?:commit|sha-?256)(?:\s+(?:hash|prefix))?\s*[:=]?\s*[0-9a-f]{6,64}\b|(?<!\w)(?:[0-9a-f]{40}|[0-9a-f]{64})(?!\w))",
    "repository path": r"(?<![\w/:])(?:\.{1,2}/|/)?(?:[A-Za-z0-9_.-]+/)+[A-Za-z0-9_.-]*[A-Za-z0-9_-](?![\w/])",
    # A slug joins a work-record noun to a padded number, version, or packet name: packet-07-flash, flash_bench_v2.
    "internal slug": r"(?i:(?<![\w./-])(?:"
                     r"(?=[\w-]*(?<![a-z0-9])(?:bench(?:mark)?|packet|case|campaign|sweep|run|fixture|scenario)s?(?![a-z0-9]))"
                     r"(?=[\w-]*(?<![a-z0-9])(?:0\d+|v\d+)(?![a-z0-9]))"
                     r"|(?=(?:[a-z0-9]+[-_]){2,}(?:packet|\d+)(?![\w-]))"
                     r"(?=[\w-]*(?<![a-z0-9])(?:bench(?:mark)?|packet|campaign|fixture)s?(?![a-z0-9]|-scale))"
                     r")[a-z0-9]+(?:[-_][a-z0-9]+)+(?![\w/-]|\.\w))",
    # A raw name: snake_case with letter-led segments of two or more characters (not x_i or T_c), or a CamelCase class of three humps or an acronym and two humps (OpenType and MathJax are product names).
    "snake_case name": r"(?<![\w./\\@#${-])[a-z][a-z0-9]+(?:_[a-z][a-z0-9]+)+(?![\w/@])",
    "CamelCase name": r"(?<![\w./\\@#${-])(?:(?:[A-Z][a-z0-9]+){3,}|[A-Z]{2,}[0-9]*(?:[A-Z][a-z0-9]+){2,})(?![\w@])",
}
UNCODED = ("internal slug", "snake_case name", "CamelCase name")  # reported outside inline code
_ELEMENTS = ("H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru "
             "Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Po At "
             "Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md No Lr Rf Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og D").split()
FORMULA = re.compile(rf"(?:(?:{'|'.join(_ELEMENTS)})\d*)+")
PROPER_NAMES = frozenset(
    "PyTorch SciPy NumPy GitHub GitLab PowerPoint LibreOffice OpenOffice JavaScript TypeScript TensorFlow JupyterLab ParaView "
    "PubChem ChemSpider ChemDraw CoolProp ChemSep ScienceDirect ResearchGate MathWorks OpenCode KalarisLabs WebPlotDigitizer".split())
SURNAME = re.compile(r"(?:Mc|Mac|Du|De|Di|Le|La|Van|Von)[A-Z]|Vander[A-Z]")
GREEK = frozenset("alpha beta gamma delta epsilon zeta eta theta kappa lambda mu nu xi rho sigma tau phi chi psi omega".split())


def raw_name(category, value):
    """Whether a snake_case or CamelCase match is a code name, not a formula, software, organization, or person's name, or math symbol."""
    if category == "snake_case name":
        return value.split("_")[0] not in GREEK and not re.fullmatch(IDENTIFIERS["internal slug"], value)
    return not (FORMULA.fullmatch(value) or value in PROPER_NAMES or SURNAME.match(value))


# A slug named as a command documents the software.
COMMAND_BEFORE = re.compile(r"\b(?:command|script|executable|invok(?:e|es|ed|ing)|execut(?:e|es|ed|ing))\s+$", re.I)
COMMAND_AFTER = re.compile(r"\s+(?:(?:command|subcommand|script|executable|CLI)\b|--[a-z0-9])", re.I)
# Code-style numbers in prose (scientific-writing.md#equations-quantities-and-units).
PRINT_FORM = re.compile(r"(?<![\w.])(?:0|[1-9]\d*)(?:\.\d+)?[eE][-+]?\d+(?![\w.])|\d\s*\*\s*\d|(?<![\w.])\d+(?:\.\d+)?[kM](?!\w)")
SUPERSCRIPT = str.maketrans("⁻⁰¹²³⁴⁵⁶⁷⁸⁹", "-0123456789")
# A magnitude written as mantissa × 10^exponent, E-notation, Unicode superscripts, or a long decimal.
MAGNITUDE = re.compile(
    r"(?<![\w.])(?:(?P<m>\d+(?:\.\d+)?)\s*(?:\\times|\\cdot|×|·)\s*)?10\s*"
    r"(?:\^\s*\{?\s*(?P<e>[-−]\s*\d+)|(?P<u>⁻[⁰¹²³⁴⁵⁶⁷⁸⁹]+))"
    r"|(?<![\w.])(?P<em>\d+(?:\.\d+)?)[eE](?P<ee>-\d+)(?![\w.])"
    r"|(?<![\w.])(?P<d>0\.0{5,}\d+)")
ROUNDOFF_CONTEXT = re.compile(r"(?i)\b(?:residual|toleran|numerical\s+error|round|converg|agree|differ|certificat)")
NUMERIC_VALUE = re.compile(
    r"(?<!\w)[+−-]?(?:10\s*\^\s*[+−-]?\s*\d+|(?:\d{1,3}(?:,\d{3})+|\d+|(?=\.\d))(?:\.\d+)?"
    r"(?:[eE][+−-]?\d+|\s*[×·]\s*10(?:[⁺⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+|\s*\^\s*[+−-]?\s*\d+))?)(?!\w|\.\d)"
)
SENTENCE_END = re.compile(r"(?<=[.!?])[”’\"')\]]*(?:\s+|$)")
LINK_TARGET = r"(?:[A-Za-z][\w+.-]*://|www\.)\S+|\b10\.\d{4,9}/[^\s}]+"


def without_declarations(text, suffix):
    """Keep required declarations out of terminology enforcement."""
    if suffix == ".tex":
        heads = [(match, group(text, options(text, match.end()))) for match in SECTION.finditer(text)]
        text = hide(r"\\begin\{(funding|disclaimer|conflictsofinterest|competinginterests)\}.*?\\end\{\1\}", text, re.S)
    elif suffix in {".md", ".qmd"}:
        visible = dict(prose_lines(text))
        heads = []
        offset = 0
        for number, line in enumerate(text.splitlines(keepends=True), 1):
            if heading := re.match(r"^#{1,6}[ \t]+(.+)", visible.get(number, "")):
                heads.append((offset, (offset + heading.start(1), offset + heading.end(1))))
            offset += len(line)
        return hide_declaration_sections(text, heads)
    else:
        return text
    return hide_declaration_sections(text, [(match.start(), title) for match, title in heads])


def hide_declaration_sections(text, heads):
    for index, (start, title) in enumerate(heads):
        if title and DECLARATION.search(text[title[0]:title[1]]):
            end = heads[index + 1][0] if index + 1 < len(heads) else len(text)
            text = text[:start] + hide(r"[^\n]", text[start:end]) + text[end:]
    return text


def visible_lines(text, suffix, math=False, prose_only=False, macros=None):
    """Mask commands and metadata while retaining source line numbers."""
    if suffix == ".txt":  # plain or extracted text has no frontmatter, fences, links or indented code
        yield from ((str(number), line) for number, line in enumerate(text.splitlines(), 1))
        return
    if suffix == ".tex":
        yield from ((str(number), line) for number, line in enumerate(
            tex_visible(text, macros or {}, math, prose_only).splitlines(), 1))
        return
    text = typst_markup(text) if suffix == ".typ" else hide(r"<!--.*?-->", text, re.S)
    if not math:
        text = hide(r"(?s)\$\$.*?\$\$|(?<!\\)\$[^$]*\$|\\\(.*?\\\)|\\\[.*?\\\]", text)
    if prose_only:
        text = hide(r"<table\b[^>]*>.*?</table\s*>", text, re.S | re.I)
        text = hide(r"(?m)^ {0,3}[^\n]*\|[^\n]*\n"
                    r" {0,3}\|?[ \t]*:?-+:?(?:[ \t]*\|[ \t]*:?-+:?)*[ \t]*\|?[ \t]*$"
                    r"(?:\n {0,3}[^\n]*\|[^\n]*)*", text)
    fence = None
    metadata = False
    caption = False
    for number, line in enumerate(text.splitlines(), 1):
        if number == 1 and line.strip() == "---":
            metadata = True
            continue
        if metadata and line.strip() in {"---", "..."}:
            metadata = caption = False
            continue
        marker = re.match(r"^\s*(`{3,}|~{3,})", line)
        if marker:
            fence = None if fence == marker[1][0] else marker[1][0]
            continue
        option = re.match(r"\s*#\|\s*(.*)", line)
        if metadata or option:
            field = re.match(r"\s*([\w-]+):\s*(.*)", option[1] if option else line)
            if field:
                caption = field[1] in {"title", "subtitle", "fig-cap", "tbl-cap", "fig-alt"}
                line = field[2] if caption else ""
            elif option and caption:
                line = option[1]
            elif not caption or not line.startswith((" ", "\t")):
                continue
        elif fence or (suffix != ".typ" and line.startswith(("    ", "\t"))):
            continue
        line = hide(r"`[^`]*(?:[A-Za-z_]\w*\(|\s=\s)[^`]*`", line)
        line = hide(r"`+(?:\{[rR]|\{python|python[\d.]*\s|bash\s|git\s|codex\s|uv\s|quarto\s|rg\s)[^`]*`+", line)
        if prose_only:
            line = hide(r"\[[^\]\n]*@[\w:.-]+[^\]\n]*\]|\[\d+(?:\s*[,–-]\s*\d+)*\](?!\()", line)
        line = hide(r"(?<=\])\([^)]*\)|(?<=\])\[[^]]*\]|^\s{0,3}\[(?!\^)[^]]+\]:.*|\{[^}]*#[^}]*\}|(?<!\w)@[\w:.-]+", line)
        yield str(number), line


def figure_text(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    def literals(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value, False
        if isinstance(node, (ast.List, ast.Tuple, ast.JoinedStr)):
            pieces = [literals(item) for item in (node.values if isinstance(node, ast.JoinedStr) else node.elts)]
            return ("" if isinstance(node, ast.JoinedStr) else " ").join(p[0] for p in pieces), any(p[1] for p in pieces)
        return " ", True
    for call in ast.walk(tree):
        if not isinstance(call, ast.Call):
            continue
        name = getattr(call.func, "attr", getattr(call.func, "id", ""))
        nodes = [kw.value for kw in call.keywords if kw.arg in {"xlabel", "ylabel", "title", "label"}
                 or (name == "legend" and kw.arg == "labels") or (name in {"text", "annotate"} and kw.arg in {"s", "text"})]
        position = 2 if name == "text" else 0
        if name in {"xlabel", "ylabel", "title", "suptitle", "set_xlabel", "set_ylabel", "set_title", "text", "annotate", "set_xticklabels", "set_yticklabels"} and len(call.args) > position:
            nodes.append(call.args[position])
        for node in nodes:
            text, dynamic = literals(node)
            yield str(node.lineno), text
            if dynamic:
                yield str(node.lineno), None


def slide_text(path):
    with zipfile.ZipFile(path) as archive:
        for part in sorted(archive.namelist()):
            if not re.fullmatch(r"ppt/slides/slide\d+\.xml", part):
                continue
            ns = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
            for number, paragraph in enumerate(ET.fromstring(archive.read(part)).iter(ns + "p"), 1):
                text = "".join(
                    "\n" if el.tag == ns + "br" else el.text or ""
                    for el in paragraph.iter() if el.tag in {ns + "t", ns + "br"})
                yield f"{part}:paragraph {number}", text


class EditorialStyle:
    """Read the document sources and machine-readable decisions from STYLE once."""

    def __init__(self, root, notices):
        self.root = root
        self.path = root / find_records_dir(root) / "writing/STYLE.md"
        self.notices = notices
        self.sections = [((), [])]
        if self.path.is_file():
            for number, line in enumerate(self.path.read_text(encoding="utf-8").splitlines(), 1):
                if line.startswith("## "):
                    self.sections.append(((), []))
                elif line.startswith("Sources:"):
                    self.sections[-1] = (self.scopes(line.partition(":")[2]), self.sections[-1][1])
                else:
                    self.sections[-1][1].append((number, line))

    def scopes(self, value):
        scopes = []
        for part in value.split(";"):
            part = part.strip().strip("`")
            if not part:
                continue
            tag = re.match(r"(?i)(main|supplement):\s*(.*)", part)
            role, path = (tag[1].lower(), tag[2].strip("`")) if tag else (None, part)
            if Path(path).is_absolute() or ".." in Path(path).parts:
                self.notices.append(f"{self.path}: incomplete scan: invalid approval path")
                return []
            scopes.append((role, path))
        return scopes

    def for_file(self, path, inherited=None):
        relative = relative_path(path, self.root)
        role = ("supplement" if re.search(
            r"(?i)(?:^|[/_.-])(?:supplements?|supplementary|supporting[-_ ]information|appendix|si)(?=$|[/_.-])",
            relative) else inherited)
        explicit_role = None
        labels, exemptions, limit = set(), set(), 250
        for sources, lines in self.sections:
            for index, (tag, pattern) in enumerate(sources):
                if fnmatch.fnmatchcase(relative, pattern):
                    explicit_role = tag or explicit_role
                    # STYLE lists the main source first; included files inherit the enclosing source's role.
                    if index and not role and path.suffix.lower() in {".tex", ".md", ".qmd"}:
                        role = "supplement"
                    break
            else:
                if sources:
                    continue
            for number, line in lines:
                cells = [part.strip() for part in line.strip().strip("|").split("|")]
                decision = cells[1] if len(cells) == 3 else line.strip()
                values = re.findall(r"`([^`]+)`", decision)
                if "Approved scientific labels:" in line or "Approved numerical values:" in line:
                    numeric = "Approved numerical values:" in line
                    prefix = "Approved numerical values:" if numeric else "Approved scientific labels:"
                    if len(cells) != 3 or not decision.startswith(prefix) or not cells[2] or not values:
                        kind = "numerical-value" if numeric else "scientific-label"
                        self.notices.append(f"{self.path}:{number}: incomplete scan: malformed {kind} approval")
                    elif sources and any(fnmatch.fnmatchcase(relative, scope) for _, scope in self.scopes(cells[0])):
                        (exemptions if numeric else labels).update(values)
                elif match := re.fullmatch(r"(?i)abstract(?: word)? limit:\s*([1-9]\d*)\s+words\.?", decision):
                    if len(cells) != 3 or (cells[2] and any(fnmatch.fnmatchcase(relative, scope) for _, scope in self.scopes(cells[0]))):
                        limit = int(match[1])
                elif sources and re.search(r"(?i)\b(pointer|external|brief)\b", line):
                    self.notices.append(f"{self.path}:{number}: incomplete scan: external editorial approval requires inspection")
        return (explicit_role or role or "main", labels,
                {compact_value(tex_visible(value, {}, math=True)) for value in exemptions}, limit)

def magnitude(match):
    if match["d"]:
        return float(match["d"])
    if match["em"]:
        return float(match["em"]) * 10 ** int(match["ee"])
    exponent = match["e"] or match["u"].translate(SUPERSCRIPT)
    return float(match["m"] or 1) * 10 ** int(re.sub(r"\s", "", exponent).replace("−", "-"))


@dataclass(frozen=True)
class Finding:
    path: Path
    location: str
    kind: str
    message: str
    end: int | None = None
    label: str = ""  # the group this finding counts under in the Editorial Health Summary

    @property
    def is_advisory(self):
        return self.kind != "abstract-opener"

    def __str__(self):
        label = "warning" if self.is_advisory else "inspection"
        return f"{self.path}:{self.location}: {label}: {self.message}"

    def on_changed_lines(self, changed):
        if changed is None:
            return True
        if not self.location.isdecimal():
            return changed(self.path, 0, 0)
        return changed(self.path, int(self.location), self.end or int(self.location))


FITNESS = "numerical-testing.md#fitness-for-purpose"
WRITING = "scientific-writing.md#"


def numerical_warnings(path, lines, numeric_lines, exemptions):
    """Inspect raw print forms and small numerical values near roundoff language."""
    for location, line in lines:
        if line is None:
            continue
        line = hide(LINK_TARGET + r"|`[^`]*`", line)
        for match in PRINT_FORM.finditer(line):
            if compact_value(match[0]) in exemptions:
                continue
            yield Finding(path, location, "print-form",
                          f"print form {match[0]!r}: write the printed number ({WRITING}equations-quantities-and-units)")
    for location, line in numeric_lines:
        if line is None:
            continue
        line = hide(LINK_TARGET, line)
        for match in roundoff_values(line, exemptions):
            if not ROUNDOFF_CONTEXT.search(line[max(0, match.start() - 80):match.end() + 80]):
                continue
            value = re.sub(r"\{\s*(?=[-−])", "", match[0].strip())
            yield Finding(path, location, "roundoff",
                          f"roundoff-scale numerical detail '{value}' in a deliverable: "
                          "does it change a reported value, a conclusion or a decision? If not, move it to the record "
                          f"({FITNESS})")
            break


def compact_value(value):
    return re.sub(r"[\s{}]", "", value)


def roundoff_values(text, exempt):
    for match in MAGNITUDE.finditer(text):
        if compact_value(match[0]) not in exempt and 0 < magnitude(match) <= 1e-6:
            yield match


def density_warnings(path, lines):
    start = previous = count = 0
    for location, line in lines:
        number = int(location)
        line = hide(LINK_TARGET + r"|`[^`]*`", line)
        if number != previous + 1 or not line.strip():
            start = count = 0
        previous = number
        # shortcut: punctuation and source-line boundaries approximate sentences; inspect the rendered prose for abbreviations or generated text.
        for index, part in enumerate(SENTENCE_END.split(line)):
            if index:
                start = count = 0
            if not part.strip():
                continue
            start = start or number
            before = count
            count += sum(1 for _ in NUMERIC_VALUE.finditer(part))
            if before <= 4 < count:
                yield Finding(path, str(start), "sentence-density",
                              "numeric density: more than four numeric values in one sentence; "
                              "use the conditions table and result plot principle (scientific-writing.md#argument)", number)


def identifier(path, location, category, value):
    return Finding(path, location, category.replace(" ", "-"),
                   f"{category} {value!r} (manuscript-review.md#reader-facing-identifiers)", label=repr(value))


def identifier_findings(paths, *, style, notices, sources=None, expansions=None, styles=None):
    files = (item for path in paths for item in (
        (i for i in path.rglob("*") if i.suffix.lower() not in EXPLICIT_SUFFIXES) if path.is_dir() else [path]))
    for path in files:
        if (not path.is_file() or path.suffix.lower() not in IDENTIFIER_SUFFIXES | EXPLICIT_SUFFIXES
                or path.resolve() == style.path.resolve()):
            continue
        try:
            _, labels, exemptions, _ = styles[path] if styles is not None else style.for_file(path)
            suffix = path.suffix.lower()
            if suffix == ".pptx":
                lines = numeric_lines = uncoded = list(slide_text(path))
            elif suffix == ".py":
                lines = numeric_lines = uncoded = list(figure_text(path))
            elif suffix == ".txt":
                lines = numeric_lines = uncoded = [(str(n), line) for n, line in enumerate(
                    path.read_text(encoding="utf-8").splitlines(), 1)]
            else:
                if suffix == ".tex" and sources:
                    text = sources[path.resolve()][0]
                    macros = expansions[path.resolve()]
                elif suffix == ".tex":
                    text, macros = prepare_tex(path.read_text(encoding="utf-8"))
                else:
                    text, macros = path.read_text(encoding="utf-8"), {}
                lines = list(visible_lines(text, suffix, macros=macros))
                numeric_lines = visible_lines(text, suffix, math=True, macros=macros)
                uncoded = visible_lines(without_code(text, suffix), suffix, macros={
                    name: without_code(body, suffix) for name, body in macros.items()})
            uncoded = [(location, hide(LINK_TARGET, line)) for location, line in uncoded if line is not None]
            for location, line in uncoded:
                for category in UNCODED:
                    for match in re.finditer(IDENTIFIERS[category], line):
                        if match[0] in labels or (category == "internal slug" and (
                                COMMAND_BEFORE.search(line[:match.start()]) or COMMAND_AFTER.match(line, match.end()))):
                            continue
                        if category == "internal slug" or raw_name(category, match[0]):
                            yield identifier(path, location, category, match[0])
            for location, line in lines:
                if line is None:
                    notices.append(f"{path}:{location}: incomplete scan: dynamic figure label; inspect assembled figure")
                    continue
                line = hide(LINK_TARGET, line)
                for category, pattern in IDENTIFIERS.items():
                    if category in UNCODED:  # reported above, outside inline code
                        continue
                    for match in re.finditer(pattern, line):
                        value = match[0]
                        if category == "run/fit label" and value in labels:
                            continue
                        if category == "hash" and re.fullmatch(r"[0-9a-fA-F]+", value) and not (re.search(r"\d", value) and re.search(r"[a-f]", value, re.I)):
                            continue
                        if category == "repository path" and not looks_like_path(value):
                            continue
                        yield identifier(path, location, category, value)
            yield from numerical_warnings(path, lines, numeric_lines, exemptions)
            if suffix in {".md", ".qmd", ".tex", ".typ"}:
                yield from density_warnings(path, visible_lines(text, suffix, prose_only=True, macros=macros))
        except (OSError, UnicodeError, ValueError, SyntaxError, zipfile.BadZipFile, ET.ParseError, RuntimeError) as error:
            notices.append(f"{path}: incomplete scan: {error}")


def looks_like_path(value):
    if value.endswith(("/.style", "/.append", "/.code")):  # PGF keys in figure options
        return False
    # A bare mixture or material name with slashes has no repository prefix or file extension.
    return value.startswith(("./", "../", "/", "analyses/", "docs/", "scripts/", "src/",
                             "tests/", "results/", "data/", "plugin/")) or Path(value).suffix.lower() in {
        ".py", ".tex", ".qmd", ".md", ".csv", ".tsv", ".json", ".yaml", ".yml", ".toml",
        ".parquet", ".npz", ".npy", ".pdf", ".png", ".svg", ".pptx", ".whl"
    }


def identifier_warnings(paths, *, root=None):
    """Keep the Stop hook's advisory-only, changed-file interface."""
    root = root or Path.cwd()
    notices = []
    style = EditorialStyle(root, notices)
    findings = list(identifier_findings(paths, style=style, notices=notices))
    return [*(str(finding) for finding in findings), *dict.fromkeys(notices)]


WORDS = re.compile(r"[^\W\d_]+(?:[’'-][^\W\d_]+)*")
CLAUSE_TOKEN = re.compile(NUMERIC_VALUE.pattern + "|" + WORDS.pattern)
# Match wording that calls for inspection of the numerical result record.
NON_RESULT = re.compile(r"\b(?:did not converge|not established|unconverged|cause unknown|provisional)\b", re.I)
# Use hedge words only in the final sentence of a section or caption.
HEDGE = re.compile(r"\b(?:however|nevertheless|only|may|might|could|subject to|except|"
                   r"caveat|limitation|remains? uncertain|should be interpreted with caution)\b", re.I)
# Review coverage terms in abstracts and conclusions, where they can broaden the headline claim.
CERTAINTY = re.compile(r"\b(?:every|all|confirmed|verified)\b", re.I)
CONCLUSIONS = re.compile(r"(?i)^(?:(?:summary|discussion) and )?conclusions?\b")
CLAIM_CITATION = re.compile(
    r"\\(?:[A-Za-z]*cite[A-Za-z]*)\*?(?:\s*\[[^\]]*\])*\s*\{[^}]+\}"
    r"|\[[^\]\n]*@[\w:.-]+[^\]\n]*\]"
    r"|\[\d+(?:\s*[,–-]\s*\d+)*\](?!\()"
)
CLAIM_REFERENCE = re.compile(
    r"\\(?:eq|page|auto|c|C|name|v|V)?ref\*?\s*\{[^}]+\}"
    r"|(?<![\w.])@(?:eq|fig|tbl|sec|app|lst)-[\w-]+"
    r"|\b(?:Eqs?\.?|Equations?|Figs?\.?|Figures?|Tables?|Tbls?\.?|Tabs?\.?|Sections?|Secs?\.?|"
    r"Appendices|Appendix|Supplement(?:ary)?)\s*(?:~?\s*\(?[A-Z]?\d+|§\s*\d+|\\(?:eq|c|C|auto)?ref)"
    r"|§\s*\d+",
    re.I,
)


# Qualifier phrases whose repetition across sections marks defensive boilerplate. Each match holds the
# whole limit: its polarity, quantifier, and object, so different limits never share a phrase.
_SCOPED = r"(?:tested|examined|studied|considered|investigated|inspected|explored|surveyed|assessed)"
_INNER = r"(?:(?!(?:is|are|was|were|be|been|has|have|had|and|we)\b)[\w-]+\s+)"
_SCOPE_NOUN = (r"(?:ranges?|conditions|cases?|systems?|domains?|versions?|temperatures|pressures|compositions|mixtures?|regions?"
               r"|windows?|sets?|intervals?|limits?|configurations?|samples?|points?|grids?|states?|models?|materials|codes?"
               r"|solvers?|species|compounds?|datasets?)")
QUALIFIER = re.compile(
    r"\b(?:make\s+no\s+claims?|(?:do|does)\s+not\s+(?:claim|(?:by\s+(?:itself|themselves)\s+)?"
    r"(?:establish|imply|guarantee|prove|demonstrate)))\b.*"
    r"|\b(?:(?:not|only|except|never|even|mostly)\s+)?"
    r"(?:in|on|at|for|within|under|over|across|among|throughout|to)\s+(?:(?:the|an?|these|those|our)\s+)?(?:"
    + _SCOPED + r"\s+(?:[\w-]+\s+){0,3}?" + _SCOPE_NOUN + r"\b"
    r"|" + _INNER + r"{1,4}?" + _SCOPED + r"\b(?!\s+(?:at|by|with|using|from|as|through|via|to)\b)"
    r"|(?:(?:all|any|each|every)\s+)?regular\s+(?:[\w-]+\s+)?(?:branch(?:es)?|regions?|regimes?|domains?)\b"
    r"|(?:same\s+)?(?:stated|declared)\s+(?:scope|limits?|bounds|domain|conditions|assumptions|caveats)\b)"
    r"(?:\s+(?:for|of|with|in|at|above|below|between|near)\s+.*)?", re.I)  # the limit's own object, such as "for methane"
NEGATION = re.compile(r"\b(?:not|no|never|neither|nor|none|cannot|without|fail(?:s|ed)?|\w+n['’]t)\b", re.I)
CLAUSE_BREAK = re.compile(r"[,;:()]|\b(?:and|but|while|whereas|although|though|because)\b", re.I)
INTERJECTION = re.compile(r",\s*(?:however|therefore|thus|in general|generally|in fact)\s*,", re.I)
ARTICLES = re.compile(r"\b(?:the|an?|these|those)\s+")
# Commentary on the manuscript's own history or candor, which a reader outside the project cannot use.
META_COMMENTARY = re.compile(
    r"\b(?:we|the authors)\s+(?:apologi[sz]e|regret)\b"
    r"|^(?:to be|in the interest of)\s+(?:\w+\s+)?(?:honest|transparent|candid|honesty|transparency|candor|disclosure),"
    r"|\b(?:honestly|candidly)\s+(?:report|state|disclose|note|acknowledge)(?:s|d|ed)?\b"
    r"|\b(?:referee|reviewer|review|revision)\s+rounds?\b"
    r"|\b(?:previous|prior|earlier)\s+drafts?\b"
    r"|\b(?:requested\s+by|at\s+the\s+request\s+of|in\s+response\s+to)\s+(?:an?|the|one)\s+(?:\w+\s+)?(?:referee|reviewer)s?\b", re.I)
_TERM = r"\d*\.\d+\s*[·×*]?\s*[A-Za-z](?![A-Za-z0-9])"
WEIGHTED_SUM = re.compile(r"(?<![\w.])(?:" + _TERM + r"|\d+(?:\.\d+)?)(?:\s*[+−-]\s*" + _TERM + r")+")
# A letter after one of these nouns labels a place or choice, not a quantity.
LETTER_LABEL = re.compile(r"\b(?:options?|sections?|cases?|steps?|panels?|appendix|appendices|figures?|tables?|methods?|parts?|routes?"
                          r"|stages?|types?|groups?|pages?|runs?|items?|columns?|rows?)\s+\(?[A-Za-z]\)?(?![A-Za-z0-9])", re.I)
SCORING = re.compile(r"\b(?:rank|scor|heuristic|priorit|tie-?break)\w*", re.I)
VERIFICATION_TABLE = re.compile(
    r"\bulps?\b|\bstencils?\b|\bround-?off\b|\bfinite[- ]differences?\b|\bchecksums?\b|\bresiduals?\b|\bverification\b", re.I)
TABLE_BLOCK = re.compile(r"\\begin\{((?:sideways)?table\*?|" + TABULAR + r")\}.*?\\end\{\1\}", re.S)
# Advisory lengths: about one printed page of numbers, or half a page of verification output.
RAW_ROWS, VERIFICATION_ROWS = 40, 20


def _raw_paragraph_text(passage: Passage, cache: dict[Path, list[str]]) -> str:
    lines = cache.get(passage.path)
    if lines is None:
        try:
            lines = passage.path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeError):
            lines = []
        cache[passage.path] = lines
    chunk = "\n".join(lines[max(0, passage.line - 1) : passage.end])
    suffix = passage.path.suffix.lower()
    if suffix == ".tex":
        chunk = re.sub(r"(?<!\\)%[^\n]*", "", chunk)
    elif suffix in {".md", ".qmd"}:
        chunk = re.sub(r"<!--.*?-->", "", chunk, flags=re.S)
    return chunk


@dataclass(frozen=True)
class Passage:
    path: Path
    line: int
    text: str

    @property
    def end(self):
        return self.line + self.text.count("\n")

    def finding(self, kind, message, anchor, label=""):
        return Finding(self.path, str(self.line), kind, f"{message} ({anchor})", self.end, label)

    def sentences(self):
        # shortcut: punctuation splits sentences; inspect the assembled prose around abbreviations.
        start = 0
        boundaries = [(match.start() + len(match[0].rstrip()), match.end())
                      for match in SENTENCE_END.finditer(self.text)]
        for end, next_start in [*boundaries, (len(self.text), len(self.text))]:
            chunk = self.text[start:end]
            content = chunk.strip()
            if content:
                offset = start + len(chunk) - len(chunk.lstrip())
                yield Passage(self.path, self.line + self.text.count("\n", 0, offset), content)
            start = next_start


def tex_passages(path, sources, display, macros, stack=()):
    text, _, links, error = sources[path]
    if error or path in stack:
        return
    newlines = [match.end() for match in re.finditer("\n", text)]
    for kind, start, end, content in tex_events(text, links):
        if kind == "include":
            yield from tex_passages(content, sources, display, macros, (*stack, path))
        else:
            printed = tex_visible(text[start:end] if content is None else content, macros, math=True, prose_only=True)
            printed = hide(LINK_TARGET, printed)
            stripped = printed.strip()
            if stripped or kind.endswith(" abstract"):
                line = bisect_right(newlines, start) + 1 + printed[:len(printed) - len(printed.lstrip())].count("\n")
                yield kind, Passage(display[path], line, stripped)


def markdown_passages(path):
    # shortcut: headings and pipe tables cover manuscript Markdown; custom Quarto layouts need a rendered read.
    text = path.read_text(encoding="utf-8")
    for table in markdown_tables(text):
        for cells, line in [(table["headers"], table["start"] + 1),
                            *((row["cells"], row["index"] + 1) for row in table["rows"])]:
            for cell in cells:
                yield "cell", Passage(path, line, hide(LINK_TARGET, cell))
    paragraph = []
    start = previous = 0
    for loc, line in [*visible_lines(text, path.suffix.lower(), math=True, prose_only=True), ("0", "")]:
        number = int(loc)
        heading = re.match(r"^#{1,6}\s+(.*)", line)
        line = hide(LINK_TARGET + r"|`[^`]*`", line).strip()
        if paragraph and (number != previous + 1 or not line or heading):
            yield "paragraph", Passage(path, start, "\n".join(paragraph))
            paragraph = []
        if heading:
            yield "section", Passage(path, number, heading[1])
        elif line:
            if not paragraph:
                start = number
            paragraph.append(line)
        previous = number


def introduces(symbol, text):
    """Whether the text explicitly defines a one-letter symbol, alone or in a list of symbols."""
    text = LETTER_LABEL.sub(" ", text)
    verb = r"(?:=|(?:is|are|be|denotes?|represents?|means?|stands?\s+for|counts?|index(?:es)?)\b)"
    token = rf"(?<![A-Za-z0-9\\]){symbol}(?![A-Za-z0-9])"
    if symbol in "aA":  # an article precedes a noun
        token += rf"(?!\s+(?!{verb}|(?:and|or|the|in|as|for|to)\b)[A-Za-z]{{2,}})"
    listed = r"(?:\s*(?:,|,?\s*\b(?:and|or)\b)\s*(?:the\s+(?:[A-Za-z-]{2,}\s+){1,3})?[A-Za-z](?![A-Za-z0-9]))*"
    return bool(re.search(
        rf"\b(?i:where|let|with|denot\w*|defin\w*|symbols?|parameters?|variables?|weights?|coefficients?"
        rf"|index|indices|indicators?|terms?|factors?)\b[^.;]*?{token}"
        rf"|{token}{listed}\s*,?\s*{verb}|{token}\s*-?\s*th\b", text))


def sentence_residue(sentences, introduced):
    """Find commentary and scoring formulas that only the project's developers can read.

    `introduced` is the document's earlier text; this paragraph's text is appended to it.
    """
    texts = [" ".join(sentence.text.split()) for sentence in sentences]
    # A formula's own terms do not define its symbols.
    introduced.append(WEIGHTED_SUM.sub(" ", " ".join(texts)))
    for sentence, text in zip(sentences, texts):
        if match := META_COMMENTARY.search(text):
            yield sentence.finding("meta-commentary", f"meta-commentary {match[0]!r}: state the science, not the manuscript's history",
                                   WRITING + "scientific-prose", repr(match[0]))
        for match in WEIGHTED_SUM.finditer(text):
            symbols = {term[-1] for term in re.findall(_TERM, match[0])}
            # Either a score, or hand-set weights on an index outside any equation.
            internal = SCORING.search(text) or (
                len(symbols) > 1 and symbols & set("ijk") and not text[:match.start()].rstrip().endswith("="))
            # shortcut: definitions are read in this document's prose and table cells; check other files by eye.
            if internal and (missing := sorted(symbol for symbol in symbols
                                               if not any(introduces(symbol, part) for part in introduced))):
                yield sentence.finding("heuristic-formula",
                                       f"hand-set formula {match[0]!r}, no definition found for {', '.join(missing)}: "
                                       "define and motivate its terms, or cut it",
                                       WRITING + "scientific-prose", repr(match[0]))


def qualifier_phrases(kind, text):
    """Yield (start, phrase, negated) for scope qualifiers, and for whole hedged statements in body text."""
    # shortcut: exact phrases after dropping articles; paraphrased echoes need a read.
    text = text.rstrip(" .!?")
    scoped = list(QUALIFIER.finditer(text))
    for match in scoped:
        clause = CLAUSE_BREAK.split(INTERJECTION.sub(" ", text[:match.start()]))[-1]
        yield match.start(), match[0], bool(NEGATION.search(clause))
    if kind != "paragraph":  # parallel captions may share a whole statement
        return
    for match in re.finditer(r"[^;]+", text):
        # Drop an opener such as "However,"; keep the rest, because a list after a comma can carry the limit.
        statement = re.sub(r"^\s*(?:[A-Za-z]+\s+)?[A-Za-z]+,\s+", "", match[0]).strip()
        if (len(WORDS.findall(statement)) >= 4 and HEDGE.search(statement)
                and not any(match.start() <= item.start() < match.end() for item in scoped)):
            yield match.start(), statement, False


def qualifier_echoes(echoes):
    for uses in echoes.values():
        sections = len(set(uses.values()))
        if len(uses) < 3 or sections < 2:
            continue
        phrase = next(iter(uses))[2]
        for sentence, _, _ in uses:
            yield sentence.finding(
                "repeated-qualifier",
                f"repeated qualifier {phrase!r}: {len(uses)} uses in {sections} sections; state the boundary once, where it is defined",
                WRITING + "revision-fidelity", f"{phrase!r} ×{len(uses)} in {sections} sections")


def included_text(path, start, end, sources, roots, consumed, stack=()):
    """Return a source span with its literal includes expanded, staying inside the given folders."""
    text, _, links, _ = sources[path]
    pieces = []
    for match in INCLUDE.finditer(text, start, end):
        pieces.append(text[start:match.start()])
        start = match.end()
        child = links.get(match.start())
        if (child not in sources or sources[child][3] or child in (*stack, path)
                or not any(child.is_relative_to(root) for root in roots)):
            continue
        consumed.add(child)
        pieces.append(included_text(child, 0, len(sources[child][0]), sources, roots, consumed, (*stack, path)))
    return "".join(pieces) + text[start:end]


def table_dump_findings(sources, paths, roles, expansions, roots):
    """Flag long blocks of raw numbers in a supplement; a page of rows belongs in the deposit."""
    consumed = set()  # fragments already counted inside a parent's table
    found = []
    for path, (text, _, _, error) in sources.items():
        if (error or roles[paths[path]] != "supplement"
                or not any(path.is_relative_to(root) for root in roots)):
            continue
        for block in TABLE_BLOCK.finditer(text):
            content = included_text(path, block.start(), block.end(), sources, roots, consumed)
            line = text.count("\n", 0, block.start()) + 1
            found.extend((path, finding) for finding in table_dump(
                paths[path], line, line + block[0].count("\n"), content, expansions[path]))
    yield from (finding for path, finding in found if path not in consumed)


def table_dump(path, line, end, content, macros):
    rows = 0
    for row in re.split(r"\\\\(?:\s*\[[^\]]*\])?", content):
        cells = [tex_visible(cell, macros, math=True) for cell in re.split(r"(?<!\\)&", row)]
        numeric = sum(bool(re.search(r"\d", cell)) and not re.search(r"[A-Za-z]{3}", cell) for cell in cells)
        rows += numeric >= 2 and 2 * numeric >= len(cells)
    verification = bool(VERIFICATION_TABLE.search(tex_visible(content, macros)))
    if rows >= (VERIFICATION_ROWS if verification else RAW_ROWS):
        yield Finding(path, str(line), "table-dump",
                      f"supplement table dump: {rows} rows of {'verification output' if verification else 'raw numbers'}; "
                      "print what a reader needs and move machine-readable records to the deposit "
                      f"({WRITING}supplement)", end, f"{path}:{line} ({rows} rows)")


RESIDUE_KINDS = {*(category.replace(" ", "-") for category in IDENTIFIERS), "meta-commentary", "heuristic-formula"}
HEALTH_GROUPS = (
    ("Repeated qualifiers", {"repeated-qualifier"}),
    ("Caveat endings", {"caveat-ending"}),
    ("Unanchored paragraphs", {"unanchored-claim"}),
    ("Internal residue", RESIDUE_KINDS),
    ("Supplement table dumps", {"table-dump"}),
)


def editorial_health(findings):
    """Group the patterns that call for subtraction, so line-level advisories do not bury them."""
    lines = []
    for title, kinds in HEALTH_GROUPS:
        labels = Counter(item.label for item in findings if item.kind in kinds)
        if not labels:
            continue
        if kinds == {"repeated-qualifier"}:
            count, parts = len(labels), list(labels)
        else:
            count, parts = labels.total(), [f"{label} {number}" if number > 1 or kinds & {"caveat-ending", "unanchored-claim"}
                                            else label for label, number in labels.items()]
        parts.sort(key=lambda part: not (part.startswith("Abstract") or CONCLUSIONS.match(part)))
        if len(parts) > 12:
            parts[12:] = [f"and {len(parts) - 12} more"]
        lines.append(f"- {title}: {count} ({'; '.join(parts)})")
    if lines:
        lines.insert(0, "Editorial Health Summary (advisory; see manuscript-review.md#subtraction-and-emphasis-pass):")
    return lines


def manuscript_findings(events, roles, styles, repeated, *, claims=False, raw_cache=None, echoes=None, document=None):
    abstract = None
    heading = None
    back_matter = False  # funding, acknowledgments, and similar sections close no argument
    introduced = []
    in_abstract = False
    section_end = None
    conclusions = False
    if raw_cache is None:
        raw_cache = {}
    if echoes is None:
        echoes = defaultdict(dict)

    def section_name(passage):
        if in_abstract:
            return "Abstract"
        return " ".join(heading.text.split()) if heading else f"{passage.path.name} before first heading"

    def ending(sentence, place="closing"):
        return sentence.finding(
            "caveat-ending", "caveat ending: read the final sentence against the main finding",
            WRITING + "emphasis-in-proportion", f"{section_name(sentence)} {place}")

    for kind, passage in events:
        if kind in {"section", "back matter", "begin abstract", "end abstract"}:
            if section_end and HEDGE.search(section_end.text):
                yield ending(section_end)
            section_end = None
            conclusions = kind == "section" and bool(CONCLUSIONS.match(passage.text))
            if kind == "end abstract" or (abstract is not None and kind in {"section", "back matter"}):
                yield from abstract_findings(abstract, styles)
                abstract = None
            if kind == "begin abstract" or (kind == "section" and passage.text.casefold() == "abstract"):
                abstract = []
            in_abstract = abstract is not None
            back_matter = kind == "back matter" or (kind == "section" and bool(BACK_MATTER.fullmatch(passage.text)))
            if kind in {"section", "back matter"}:
                heading = passage
            continue
        words = len(WORDS.findall(passage.text))
        if kind == "paragraph" and abstract is None and not back_matter and RUN_IN_BACK_MATTER.match(passage.text):
            # A run-in label opens back matter as a heading does, so the section before it ends here.
            if section_end and HEDGE.search(section_end.text):
                yield ending(section_end)
            section_end = None
            conclusions = False
            back_matter = True
        if kind in {"cell", "note", "caption"}:
            limit = 12 if kind == "cell" else 60
            label = {"cell": "table cell", "note": "table note", "caption": "caption"}[kind]
            if words > limit:
                yield passage.finding(label.replace(" ", "-") + "-length",
                                      f"{label} length: {words} words (limit {limit})",
                                      WRITING + "shared-article-requirements")
        elif kind == "paragraph":
            # Count printed quantities together across all sentences in each paragraph.
            numeric_text = passage.text
            for pattern in IDENTIFIERS.values():
                numeric_text = hide(pattern, numeric_text)
            values = sum(compact_value(value) not in styles[passage.path][2]
                         for value in NUMERIC_VALUE.findall(numeric_text))
            if words > 150 and roles[passage.path] == "main":
                yield passage.finding("paragraph-length", f"paragraph length: {words} words (limit 150)",
                                      WRITING + "argument")
            if values > 6:
                yield passage.finding("paragraph-density",
                                      f"paragraph density: {values} values in {words} words (over 6)",
                                      WRITING + "argument")
            if claims and words >= 40 and not back_matter and not NUMERIC_VALUE.search(passage.text):
                raw_chunk = _raw_paragraph_text(passage, raw_cache)
                if (
                    not CLAIM_CITATION.search(raw_chunk)
                    and not CLAIM_REFERENCE.search(raw_chunk)
                    and not CLAIM_REFERENCE.search(passage.text)
                ):
                    yield passage.finding(
                        "unanchored-claim",
                        f"unanchored prose paragraph ({words} words): zero numbers, citations, or equation/figure/table/section references",
                        WRITING + "evidence-guard",
                        section_name(passage),
                    )
            if abstract is not None:
                abstract.append(passage)
        sentences = list(passage.sentences())
        if kind == "caption" and sentences and HEDGE.search(sentences[-1].text):
            yield ending(sentences[-1], "caption")
        if kind == "cell":
            introduced.append(f"symbol {passage.text}" if len(passage.text.strip()) == 1 else passage.text)
        if kind == "paragraph" and sentences and not back_matter:
            section_end = sentences[-1]
        if kind in {"paragraph", "caption", "note"}:
            yield from sentence_residue(sentences, introduced)
            place = "abstract" if in_abstract else heading or passage.path
            for sentence in sentences:
                for start, phrase, negated in qualifier_phrases(kind, " ".join(sentence.text.split())):
                    key = ARTICLES.sub("", phrase.casefold())
                    echoes[document, roles[sentence.path], key, negated].setdefault((sentence, start, phrase), place)
        for sentence in sentences:
            count = len(WORDS.findall(sentence.text))
            if count > 60 and kind != "cell":
                yield sentence.finding("long-sentence", f"long sentence: {count} words (limit 60)",
                                       WRITING + "scientific-prose")
            if match := NON_RESULT.search(sentence.text):
                yield sentence.finding("non-result", f"non-result wording {match[0]!r}: inspect the numerical evidence",
                                       "failure-triage.md#fix-before-a-negative-disposition")
            if (conclusions or abstract is not None) and (matches := CERTAINTY.findall(sentence.text)):
                terms = ", ".join(dict.fromkeys(term.lower() for term in matches))
                yield sentence.finding("certainty", f"certainty words: {terms}. Check coverage against the evidence",
                                       WRITING + "evidence-guard")
            # shortcut: exact, normalized clauses of at least eight words catch copy-paste, and miss paraphrases.
            if kind in {"paragraph", "caption", "note"}:
                for match in re.finditer(r"[^;:,]+", sentence.text):
                    clause = match[0].lstrip()
                    if len(WORDS.findall(clause)) >= 8:
                        key = " ".join(word.casefold() for word in CLAUSE_TOKEN.findall(clause))
                        offset = match.end() - len(clause)
                        repeated[key].setdefault(sentence.path, Passage(
                            sentence.path, sentence.line + sentence.text.count("\n", 0, offset), clause))
    if abstract is not None:
        yield from abstract_findings(abstract, styles)
    if section_end and HEDGE.search(section_end.text):
        yield ending(section_end)


def abstract_findings(paragraphs, styles):
    if not paragraphs:
        return
    first = paragraphs[0]
    limit = styles[first.path][3]
    words = sum(len(WORDS.findall(passage.text)) for passage in paragraphs)
    if words > limit:
        yield Finding(first.path, str(first.line), "abstract-length",
                      f"abstract length: {words} words (limit {limit}) ({WRITING}structure)",
                      max(p.end for p in paragraphs if p.path == first.path))
    opener = next(first.sentences())
    yield opener.finding("abstract-opener", "abstract opener: " + " ".join(opener.text.split()),
                         WRITING + "structure; manuscript-review.md#story-spine-read")
    for passage in paragraphs:
        for match in roundoff_values(passage.text, styles[passage.path][2]):
            line = str(passage.line + passage.text.count("\n", 0, match.start()))
            yield Finding(passage.path, line, "abstract-roundoff",
                          f"abstract roundoff: {' '.join(match[0].split())!r} ({WRITING}structure; {FITNESS})")


def git_lines(root, revision):
    def git(*args):
        result = subprocess.run(["git", "-C", str(root), "--literal-pathspecs", *args],
                                text=True, capture_output=True)
        if result.returncode:
            raise ValueError(result.stderr.strip())
        return result.stdout

    repository = Path(git("rev-parse", "--show-toplevel").strip())
    commit = git("rev-parse", "--verify", "--end-of-options", revision + "^{commit}").strip()
    tracked = set(git("ls-files", "--full-name", "-z").split("\0"))
    ranges = {}

    def changed(path, start, end):
        try:
            relative = path.resolve().relative_to(repository).as_posix()
        except ValueError:
            return False
        if relative not in tracked:
            return True
        if start == 0:
            return bool(git("diff", "--name-only", "-z", commit, "--", str(path.resolve())))
        if relative not in ranges:
            diff = git("diff", "--no-ext-diff", "--no-textconv", "--no-color", "--unified=0", commit, "--", str(path.resolve()))
            ranges[relative] = [(int(first), int(count or 1)) for first, count in
                                re.findall(r"(?m)^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", diff)]
        return any(count and first <= end and start < first + count for first, count in ranges[relative])

    return changed


def extract_pdf(pdf: Path, folder: Path, notices: list[str]) -> Path | None:
    """Write a PDF's text to a plain-text file for scanning; report an incomplete scan when pdftotext cannot."""
    if not shutil.which("pdftotext"):
        notices.append(f"{pdf}: incomplete scan: pdftotext is not installed; inspect the PDF text by eye")
        return None
    result = subprocess.run(["pdftotext", str(pdf), "-"], text=True, capture_output=True, errors="replace")
    if result.returncode:
        notices.append(f"{pdf}: incomplete scan: pdftotext failed: {result.stderr.strip() or result.returncode}")
        return None
    target = folder / f"{len(list(folder.iterdir()))}" / f"{pdf.name}.txt"
    target.parent.mkdir()
    target.write_text(result.stdout, encoding="utf-8")
    return target


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("paths", nargs="*", type=Path)
    parser.add_argument("--pdf", action="append", type=Path, default=[], metavar="PDF",
                        help="scan the text pdftotext extracts from a PDF (repeatable)")
    parser.add_argument("--forbid", action="append", default=[])
    parser.add_argument("--config", type=Path)
    parser.add_argument("--since", metavar="REV", help="report findings on lines changed since REV")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="project root containing GLOSSARY.md or GLOSSARY-MAP.md")
    parser.add_argument("--claims", action="store_true", help="advisory check for prose paragraphs >= 40 words lacking numbers, citations, or references")
    parser.add_argument("--summary-json", action="store_true", help="print only the summary counts as JSON")
    args = parser.parse_args()
    if not args.paths and not args.pdf:
        parser.error("name at least one path or --pdf")

    notices = []
    scratch = tempfile.TemporaryDirectory()
    shown_as = {}  # extracted text file -> the PDF it came from
    try:
        rules = load_personal_rules(args.config) if args.config else []
        changed = git_lines(args.root, args.since) if args.since else None
        if changed:
            in_repository = changed

            def changed(path, start, end):  # extracted text lives outside the repository: it changed when its PDF did
                return in_repository(shown_as[path], 0, 0) if path in shown_as else in_repository(path, start, end)

        style = EditorialStyle(args.root, notices)
        paths = {}
        for arg in args.paths:
            for path in sorted(i for i in arg.rglob("*") if i.suffix.lower() not in EXPLICIT_SUFFIXES) if arg.is_dir() else [arg]:
                if path.is_file() and path.suffix.lower() in TEXT_SUFFIXES | IDENTIFIER_SUFFIXES | EXPLICIT_SUFFIXES:
                    paths.setdefault(path.resolve(), path)
        for pdf in args.pdf:
            if not pdf.is_file():
                notices.append(f"{pdf}: incomplete scan: PDF not found")
            elif text := extract_pdf(pdf, Path(scratch.name), notices):
                shown_as[text] = pdf
                paths.setdefault(text.resolve(), text)
        sources = tex_sources(path for path in paths if path.suffix.lower() == ".tex")
        for path, (_, _, _, error) in sources.items():
            if error:
                notices.append(f"{path}: incomplete scan: {error}")
            else:
                shown = Path(relative_path(path, Path.cwd()))
                paths.setdefault(path, shown)
        roles, styles = {}, {}

        def select(path, inherited=None):
            if path not in paths or paths[path] in styles:
                return
            shown = paths[path]
            styles[shown] = style.for_file(shown_as.get(shown, shown), inherited)
            roles[shown] = styles[shown][0]
            if path in sources:
                for child in sources[path][2].values():
                    select(child, roles[shown])

        children = {child for _, _, links, _ in sources.values() for child in links.values()}
        roots = [path for path in sources if path not in children]
        # Cyclic include graphs still receive one bounded scan.
        for path in roots:
            select(path)
        for path, shown in paths.items():
            if shown not in roles:
                if path in sources:
                    roots.append(path)
                select(path)
        expansions = {}
        documents = {}
        for path in roots:
            macros = {}
            seen = set()

            def collect(source):
                if source in seen:
                    return
                seen.add(source)
                _, definitions, links, _ = sources[source]
                macros.update(definitions)
                for child in links.values():
                    collect(child)

            # shortcut: collect macros per manuscript with forward references; ordered TeX redefinitions need a render.
            collect(path)
            documents[path] = macros
            for member in seen:
                expansions.setdefault(member, macros)
        findings = []
        failures = violations(list(paths.values()), rules=rules, forbidden=args.forbid, root=args.root,
                              sources=sources, expansions=expansions, changed=changed, advisories=findings, shown_as=shown_as)
        findings.extend(identifier_findings(list(paths.values()), style=style, notices=notices,
                                            sources=sources, expansions=expansions, styles=styles))
        repeated = defaultdict(dict)
        raw_cache: dict[Path, list[str]] = {}
        echoes = defaultdict(dict)
        for path, macros in documents.items():
            findings.extend(manuscript_findings(tex_passages(path, sources, paths, macros), roles, styles, repeated,
                                                claims=args.claims, raw_cache=raw_cache, echoes=echoes, document=path.parent))
        for path in paths.values():
            if path.suffix.lower() in {".md", ".qmd"} and path.resolve() != style.path.resolve():
                findings.extend(manuscript_findings(markdown_passages(path), roles, styles, repeated,
                                                    claims=args.claims, raw_cache=raw_cache, echoes=echoes,
                                                    document=path.resolve().parent))
        findings.extend(qualifier_echoes(echoes))
        findings.extend(table_dump_findings(sources, paths, roles, expansions,
                                            {args.root.resolve(), *(path.parent for path in documents)}))
        for occurrences in repeated.values():
            if len(occurrences) >= 3:
                for passage in occurrences.values():
                    findings.append(passage.finding(
                        "repeated-clause", f"repeated clause in {len(occurrences)} files: {' '.join(passage.text.split())}",
                        WRITING + "fixing-a-review-finding"))
        abstract_roundoff = {(item.path, item.location) for item in findings if item.kind == "abstract-roundoff"}
        dense_paragraphs = defaultdict(list)
        for item in findings:
            if item.kind == "paragraph-density":
                dense_paragraphs[item.path].append((int(item.location), item.end))
        findings = [item for item in dict.fromkeys(findings) if item.on_changed_lines(changed)
                    and not (item.kind == "roundoff" and (item.path, item.location) in abstract_roundoff)
                    and not (item.kind == "sentence-density" and any(
                        start <= item.end <= end
                        for start, end in dense_paragraphs[item.path]))]
    except (OSError, UnicodeError, ValueError) as error:
        print(f"configuration error: {error}")
        return 2

    order = {path: index for index, path in enumerate(paths.values())}
    findings.sort(key=lambda item: (roles[item.path] == "supplement", order[item.path],
                                   int(item.location) if item.location.isdecimal() else 0))
    notices = list(dict.fromkeys(notices))
    advisories = [item for item in findings if item.is_advisory]
    kinds = Counter(item.kind for item in advisories)
    if args.summary_json:
        print(json.dumps({"kinds": kinds, "scan_notices": len(notices)}, sort_keys=True))
        return int(bool(failures))
    def shown(message):
        for text, pdf in shown_as.items():
            message = str(message).replace(str(text), f"{pdf} (extracted text)")
        return message

    for message in [*editorial_health(findings), *findings, *notices, *failures]:
        print(shown(message))
    files = Counter(shown(relative_path(item.path, args.root)) for item in advisories)
    ranks = Counter(roles[item.path] for item in advisories)
    kind_counts = ", ".join(f"{kind} {count}" for kind, count in sorted(kinds.items())) or "none"
    file_counts = ", ".join(f"{file} {count}" for file, count in files.items()) or "none"
    print(f"Summary: {len(advisories)} {'advisory' if len(advisories) == 1 else 'advisories'} "
          f"(main {ranks['main']}, supplement {ranks['supplement']}), "
          f"{len(failures)} terminology {'violation' if len(failures) == 1 else 'violations'}, "
          f"{len(notices)} scan {'notice' if len(notices) == 1 else 'notices'}. "
          f"Kinds: {kind_counts}. Files: {file_counts}.")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
