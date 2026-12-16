from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.parse import unquote
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugin"
ORG_PLUGIN_SKILLS = {
    "pse": {
        "setup", "research", "diagnose", "design", "build",
        "analyze", "review", "audit", "idaes", "data",
        "idaes-diagnose", "idaes-scale-init", "idaes-properties",
        "idaes-units-flowsheets", "idaes-costing",
    },
    "pse-visualize": {
        "plot", "tikz", "flowsheet", "latex", "quarto",
        "beamer", "touying", "write", "prose",
    },
    "pse-sources": {
        "cite", "zotero", "digitize",
    },
}
MARKDOWN_LINK = re.compile(r"\[[^\]\n]*\]\(<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\)")
FENCE = re.compile(r"(?ms)^(```|~~~).*?^\1")
SKILL_MENTION = re.compile(r"(?<![\w/.-])(pse(?:-(?:visualize|sources))?):([a-z][a-z0-9_-]*)")


def plugin_name() -> str:
    return json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["name"]


def markdown_links(text: str) -> list[str]:
    """Relative link targets outside code, so literal syntax such as `[text](target)` is ignored."""
    prose = re.sub(r"`[^`\n]*`", "", FENCE.sub("", text))
    return [target for target in MARKDOWN_LINK.findall(prose) if not re.match(r"[a-z][a-z0-9+.-]*:", target)]


def heading_anchors(path: Path) -> set[str]:
    """GitHub heading slugs, with -1, -2 suffixes for repeats, plus explicit HTML anchors."""
    text = FENCE.sub("", path.read_text(encoding="utf-8"))
    anchors = set(re.findall(r'<a\s+(?:id|name)="([^"]+)"', text))
    repeats: dict[str, int] = {}
    for heading in re.findall(r"(?m)^#{1,6}\s+(.+?)\s*#*\s*$", text):
        slug = re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
        anchors.add(f"{slug}-{repeats[slug]}" if slug in repeats else slug)
        repeats[slug] = repeats.get(slug, 0) + 1
    return anchors


class PayloadStructureTests(unittest.TestCase):
    def test_manifests_and_catalog_match_org_conventions(self) -> None:
        name = plugin_name()
        self.assertIn(name, ORG_PLUGIN_SKILLS)
        repo_slug = "agentic-pse" if name == "pse" else name
        expected_url = f"https://github.com/agentic-pse/{repo_slug}"

        self.assertFalse((ROOT / "extensions").exists())
        self.assertFalse((ROOT / ".codex-plugin").exists())
        self.assertFalse((ROOT / "pse-plugin").exists())

        codex_manifest = json.loads((PLUGIN / ".codex-plugin/plugin.json").read_text(encoding="utf-8"))
        for host in (".codex-plugin", ".claude-plugin", ".antigravity-plugin"):
            manifest = json.loads((PLUGIN / host / "plugin.json").read_text(encoding="utf-8"))
            self.assertEqual(name, manifest["name"], host)
            self.assertEqual(expected_url, manifest["homepage"], host)
            self.assertEqual(expected_url, manifest["repository"], host)
            self.assertNotIn("version", manifest, host)

        antigravity = json.loads((PLUGIN / ".antigravity-plugin/plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(codex_manifest["skills"], antigravity["skills"])
        self.assertEqual(codex_manifest["interface"]["displayName"], antigravity["displayName"])

        catalog = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(name, catalog["name"])
        local_entries = [entry for entry in catalog["plugins"] if entry["name"] == name]
        self.assertEqual(1, len(local_entries))
        self.assertEqual("./plugin", local_entries[0]["source"])
        self.assertEqual(PLUGIN.resolve(), (ROOT / local_entries[0]["source"]).resolve())

        files = [*PLUGIN.rglob("*"), *(ROOT / "scripts").iterdir(), ROOT / "install.sh"]
        text = "\n".join(
            path.read_text(encoding="utf-8", errors="replace")
            for path in files
            if path.is_file() and path.suffix in {".md", ".py", ".sh", ".json", ".txt", ".yaml"}
        )
        self.assertNotIn("PSE execution mode", text)

    def test_skills_packs_and_openai_yaml_hygiene(self) -> None:
        name = plugin_name()
        expected_skills = ORG_PLUGIN_SKILLS[name]
        disk_skills = {path.name for path in (PLUGIN / "skills").iterdir() if path.is_dir()}
        self.assertEqual(expected_skills, disk_skills)

        pack_data = json.loads((PLUGIN / "packs.json").read_text(encoding="utf-8"))
        packs = pack_data["packs"]
        pack_members = [skill for pack in packs.values() for skill in pack["skills"]]
        self.assertEqual(sorted(disk_skills), sorted(pack_members))
        for pack_name, pack in packs.items():
            self.assertLessEqual({"label", "description", "default", "skills"}, set(pack), pack_name)
            self.assertIn(pack["default"], {"always", "auto", "opt-in"}, pack_name)
        for skill, assets in pack_data.get("extra_assets", {}).items():
            self.assertIn(skill, disk_skills)
            for asset in assets:
                self.assertTrue((PLUGIN / asset).exists(), f"{skill}: {asset}")

        references = {path.stem for path in (PLUGIN / "references").rglob("*.md")} | {
            path.stem for path in (PLUGIN / "kit").glob("*.md")
        }
        for skill in sorted(disk_skills):
            skill_md = PLUGIN / "skills" / skill / "SKILL.md"
            self.assertLessEqual(skill_md.stat().st_size, 12_000, skill)
            frontmatter = yaml.safe_load(skill_md.read_text(encoding="utf-8").split("---", 2)[1])
            self.assertEqual(skill, frontmatter["name"])
            self.assertIn("Use when", frontmatter["description"])
            self.assertLessEqual(len(frontmatter["description"]), 300)
            self.assertNotRegex(frontmatter["description"], r"(?i)sub-?agent")
            routing = frontmatter["metadata"]["pse-routing"]
            self.assertTrue(routing["direct"], skill)
            for kind in ("direct", "conditional"):
                self.assertLessEqual(set(routing[kind]), references, f"{skill} ({kind})")
            codex = yaml.safe_load((PLUGIN / "skills" / skill / "agents/openai.yaml").read_text(encoding="utf-8"))
            self.assertEqual(
                not codex.get("policy", {}).get("allow_implicit_invocation", True),
                frontmatter.get("disable-model-invocation", False),
            )
            interface = codex["interface"]
            self.assertTrue(interface["display_name"])
            self.assertTrue(interface["short_description"])
            self.assertTrue(
                interface["default_prompt"].startswith(f"Use ${name}:{skill}"),
                f"{skill}: {interface['default_prompt']}",
            )

    def test_links_resolve_stay_inside_plugin_and_every_reference_is_linked(self) -> None:
        references = PLUGIN / "references"
        kit = PLUGIN / "kit"
        plugin_resolved = PLUGIN.resolve()
        kit_resolved = kit.resolve()
        self.assertLess((kit / "CONTRACT.md").stat().st_size, 6_000)

        payload_docs = [
            *(PLUGIN / "skills").rglob("*.md"),
            *references.rglob("*.md"),
            *kit.glob("*.md"),
            PLUGIN / "README.md",
        ]
        repo_docs = [
            path for path in (ROOT / "README.md", ROOT / "AGENTS.md", *(ROOT / "docs").glob("*.md"))
            if path.is_file()
        ]
        inbound = {path.resolve(): 0 for path in references.rglob("*") if path.is_file()}
        broken: list[str] = []
        plugin_escapes: list[str] = []
        kit_escapes: list[str] = []

        for source in [*payload_docs, *repo_docs]:
            in_payload = source in payload_docs
            in_kit = source.resolve().is_relative_to(kit_resolved)
            for target in markdown_links(source.read_text(encoding="utf-8")):
                relative, _, anchor = unquote(target).partition("#")
                destination = (source.parent / relative).resolve() if relative else source.resolve()
                label = f"{source.relative_to(ROOT)} -> {target}"
                if in_payload and destination != source.resolve() and destination in inbound:
                    inbound[destination] += 1
                if in_payload and not destination.is_relative_to(plugin_resolved):
                    plugin_escapes.append(label)
                if in_kit and not destination.is_relative_to(kit_resolved):
                    kit_escapes.append(label)
                if not destination.exists():
                    broken.append(f"{label}: missing file")
                elif anchor and destination.suffix == ".md" and anchor not in heading_anchors(destination):
                    broken.append(f"{label}: missing anchor")

        self.assertEqual([], broken)
        self.assertEqual([], plugin_escapes)
        self.assertEqual([], kit_escapes)
        self.assertEqual(
            [],
            sorted(str(path.relative_to(plugin_resolved)) for path, count in inbound.items() if not count),
        )

    def test_link_helpers_ignore_code_and_number_repeated_headings(self) -> None:
        text = "See `[text](target)` and\n```\n[a](b.md)\n```\n[real](x.md#y) and [web](https://example.org)."
        self.assertEqual(["x.md#y"], markdown_links(text))
        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory) / "page.md"
            page.write_text("# Fit, then *check*\n## Notes\n## Notes\n```\n# not a heading\n```\n", encoding="utf-8")
            self.assertEqual({"fit-then-check", "notes", "notes-1"}, heading_anchors(page))

    def test_skill_mentions_and_soft_cross_plugin_rule(self) -> None:
        name = plugin_name()
        own_skills = ORG_PLUGIN_SKILLS[name]
        contract = (PLUGIN / "kit/CONTRACT.md").resolve()

        scan_roots = [PLUGIN, ROOT / "docs"]
        if (ROOT / "examples").is_dir():
            scan_roots.append(ROOT / "examples")
        sources = [
            *(path for path in (ROOT / "README.md", ROOT / "AGENTS.md") if path.is_file()),
            *(
                path
                for base in scan_roots
                for path in base.rglob("*")
                if path.is_file()
                and "__pycache__" not in path.parts
                and path.suffix in {".md", ".py", ".sh", ".json", ".yaml", ".yml", ".tex", ".typ", ".txt"}
            ),
        ]

        unknown_mentions: list[str] = []
        unguarded_cross_mentions: list[str] = []
        for path in sources:
            text = path.read_text(encoding="utf-8", errors="replace")
            in_payload = path.resolve().is_relative_to(PLUGIN.resolve())
            is_contract = path.resolve() == contract
            for lineno, line in enumerate(text.splitlines(), start=1):
                for prefix, skill in SKILL_MENTION.findall(line):
                    allowed = ORG_PLUGIN_SKILLS.get(prefix, set())
                    if skill not in allowed:
                        unknown_mentions.append(f"{path.relative_to(ROOT)}:{lineno}: {prefix}:{skill}")
                    elif in_payload and not is_contract and prefix != name and "installed" not in line.casefold():
                        unguarded_cross_mentions.append(
                            f"{path.relative_to(ROOT)}:{lineno}: {prefix}:{skill} missing 'installed'"
                        )

        self.assertEqual([], unknown_mentions)
        self.assertEqual([], unguarded_cross_mentions)

        payload_text = "\n".join(
            path.read_text(encoding="utf-8", errors="replace")
            for path in PLUGIN.rglob("*")
            if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"
        ).casefold()
        self.assertNotIn("requires the core pse", payload_text)
        self.assertNotIn("optional companion", payload_text)

    def test_literature_sources_citations_resolve_locally(self) -> None:
        lit_files = list((PLUGIN / "references").rglob("literature-sources.md"))
        for lit in lit_files:
            lit_text = lit.read_text(encoding="utf-8")
            sibling_text = "\n".join(
                path.read_text(encoding="utf-8")
                for path in (PLUGIN / "references").rglob("*.md")
                if path != lit
            )
            entries = [line[2:].strip() for line in lit_text.splitlines() if line.startswith("- ")]
            self.assertTrue(entries, f"{lit} has no bibliography entries")
            uncited: list[str] = []
            for entry in entries:
                head = entry.split(".", 1)[0].split(",")[0].strip()
                tokens = {head}
                tokens.update(re.findall(r"\(([A-Za-z0-9][A-Za-z0-9 -]{1,24})\)", entry))
                tokens.update(re.findall(r"\b(?:NIST (?:TN|SP) \d+|18R-97|NETL-PUB-\d+|V&V \d+|JCGM 100:2008)\b", entry))
                if "American Chemical Society" in entry:
                    tokens.add("ACS Guide")
                if "National Academies" in entry:
                    tokens.update({"National Academies", "NASEM"})
                if "Journal of Open Source Software" in entry:
                    tokens.add("JOSS")
                if "Journal of Fluids Engineering" in entry:
                    tokens.add("JFE")
                if "TOP Guidelines" in entry:
                    tokens.add("TOP")
                if "FAIR guiding principles" in entry:
                    tokens.add("FAIR")
                if not any(token in sibling_text for token in tokens):
                    uncited.append(entry)
            self.assertEqual([], uncited)

            unresolved: list[str] = []
            for match in re.finditer(
                r"\(([A-Z][A-Za-z-]+)(?:\s+(?:and|&)\s+[A-Z][A-Za-z-]+|\s+et\s+al\.)?,?\s+(19\d\d|20\d\d)\)",
                sibling_text,
            ):
                author, year = match.group(1), match.group(2)
                matched = (
                    ("National Academies" in lit_text and year in lit_text)
                    if author == "NASEM"
                    else (author in lit_text and year in lit_text)
                )
                if not matched:
                    unresolved.append(match.group(0))
            self.assertEqual([], unresolved)

    def test_package_inventory_stages_clean_payload(self) -> None:
        name = plugin_name()
        expected_skills = ORG_PLUGIN_SKILLS[name]
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "staged"
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts/package_inventory.py"),
                    "stage",
                    name,
                    str(destination),
                    "--commit",
                    "0" * 40,
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(0, result.returncode, result.stderr)
            identity = json.loads(result.stdout)
            self.assertEqual(name, identity["pluginId"])
            self.assertEqual(sorted(expected_skills), sorted(identity["payloadSkills"]))
            self.assertEqual((PLUGIN / "packs.json").read_bytes(), (destination / "packs.json").read_bytes())
            for kit_rel in (
                Path("kit/BANNED.md"),
                Path("kit/CONTRACT.md"),
                Path("kit/check_prose.py"),
                Path("kit/manuscript_text.py"),
                Path("kit/pse_contract.py"),
            ):
                self.assertEqual((PLUGIN / kit_rel).read_bytes(), (destination / kit_rel).read_bytes(), kit_rel)
            for excluded in (
                "archive", "tests", "docs", "examples", "pse-zotero",
                "AGENTS.md", ".claude-plugin/marketplace.json",
            ):
                self.assertFalse((destination / excluded).exists(), excluded)
            self.assertEqual([], list(destination.rglob("role-models.json")))
            self.assertFalse(
                any(
                    path.name == "__pycache__" or path.suffix in {".pyc", ".pyo"}
                    for path in destination.rglob("*")
                )
            )


if __name__ == "__main__":
    unittest.main()
