from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parents[1]
INSTALL_SCRIPT = REPO_ROOT / "install.sh"
INSTALL_PY = REPO_ROOT / "install.py"
SYNC_KIT = REPO_ROOT / "scripts/sync-kit.py"
PLUGIN_SOURCE = REPO_ROOT / "plugin"
PLUGIN_META = json.loads((PLUGIN_SOURCE / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
PLUGIN_NAME = PLUGIN_META["name"]
DISPLAY_NAME = PLUGIN_META.get("displayName") or f"Agentic PSE ({PLUGIN_NAME})"
SHARED_DIR = f"{PLUGIN_NAME}-shared"
MANIFEST_NAME = f".{PLUGIN_NAME}-install-manifest.json"
PACK_MANIFEST = json.loads((PLUGIN_SOURCE / "packs.json").read_text(encoding="utf-8"))
PACKS = PACK_MANIFEST["packs"]
EXTRA_ASSETS = PACK_MANIFEST.get("extra_assets", {})
ALWAYS_PACKS = [name for name, pack in PACKS.items() if pack.get("default") == "always"] or [next(iter(PACKS))]
ALL_SKILLS = [skill for pack in PACKS.values() for skill in pack["skills"]]
FIRST_SKILL = ALL_SKILLS[0]
MD_LINK = re.compile(r"\]\(([^)\s]+)\)")


class InstallContract:
    """The original install.sh contract; each subclass names the entry point it runs through."""

    command: tuple[str, ...]

    def setUp(self) -> None:
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.home = Path(home.name)

    def run_install(self, *args: str) -> subprocess.CompletedProcess[str]:
        env = {**os.environ, "HOME": str(self.home), "USERPROFILE": str(self.home)}
        return subprocess.run(
            [*self.command, *args],
            cwd=REPO_ROOT,
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_help_documents_modes_and_examples(self):
        result = self.run_install("--help")
        self.assertEqual(0, result.returncode, result.stderr)
        for token in ("--target", "--copy", "--symlink", "--force", "--dry-run", "SKILL.md", "AGENTS.md"):
            self.assertIn(token, result.stdout)
        # Antigravity finds a complete payload only in its plugin folders.
        for target in (f"~/.gemini/config/plugins/{PLUGIN_NAME}", f".agents/plugins/{PLUGIN_NAME}"):
            self.assertIn(target, result.stdout)
        self.assertNotIn(".gemini/skills", result.stdout)

    def test_dry_run_does_not_create_target_for_copy_or_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            copy_target = Path(directory) / "pse-copy"
            symlink_target = Path(directory) / "pse-link"

            res_copy = self.run_install("--dry-run", "--copy", "--target", str(copy_target))
            self.assertEqual(0, res_copy.returncode, res_copy.stderr)
            self.assertIn("[dry-run]", res_copy.stdout)
            self.assertFalse(copy_target.exists())

            res_link = self.run_install("--dry-run", "--symlink", "--target", str(symlink_target))
            self.assertEqual(0, res_link.returncode, res_link.stderr)
            self.assertIn("[dry-run]", res_link.stdout)
            self.assertFalse(symlink_target.exists())
            self.assertFalse(symlink_target.is_symlink())

    def test_copy_install_populates_payload_and_guards_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / f"installed-{PLUGIN_NAME}"

            res = self.run_install("--copy", "--target", str(target))
            self.assertEqual(0, res.returncode, res.stderr)
            for expected in (
                ".claude-plugin/plugin.json",
                ".codex-plugin/plugin.json",
                ".antigravity-plugin/plugin.json",
                "kit/BANNED.md",
                "kit/CONTRACT.md",
                "kit/check_prose.py",
                "kit/manuscript_text.py",
                "kit/pse_contract.py",
                "LICENSE",
                "README.md",
                "packs.json",
                f"skills/{FIRST_SKILL}/SKILL.md",
            ):
                self.assertTrue((target / expected).is_file(), expected)
            self.assertEqual([], list(target.rglob("__pycache__")))
            # Model choice stays with the user: nothing ships or seeds a role-models file.
            self.assertEqual([], list(target.rglob("role-models.json")))
            self.assertEqual([], list(self.home.iterdir()))

            # Second copy without --force must refuse non-empty target.
            refused = self.run_install("--copy", "--target", str(target))
            self.assertNotEqual(0, refused.returncode)
            self.assertIn("not empty", refused.stderr)

            # Copy with --force succeeds when only managed PSE entries exist.
            forced = self.run_install("--copy", "--force", "--target", str(target))
            self.assertEqual(0, forced.returncode, forced.stderr)

            # Copy with --force refuses when an unrelated user file is present.
            user_file = target / "user-notes.txt"
            user_file.write_text("keep me\n", encoding="utf-8")
            refused_foreign = self.run_install("--copy", "--force", "--target", str(target))
            self.assertNotEqual(0, refused_foreign.returncode)
            self.assertIn("user-notes.txt", refused_foreign.stderr)
            self.assertEqual("keep me\n", user_file.read_text(encoding="utf-8"))

    def test_force_recognizes_an_install_by_any_one_host_manifest(self):
        for host in (".claude-plugin", ".codex-plugin", ".antigravity-plugin"):
            with self.subTest(host=host), tempfile.TemporaryDirectory() as directory:
                target = Path(directory) / PLUGIN_NAME
                for relative in ("kit/BANNED.md", f"skills/{FIRST_SKILL}/SKILL.md", f"{host}/plugin.json"):
                    (target / relative).parent.mkdir(parents=True, exist_ok=True)
                    (target / relative).write_text("{}\n", encoding="utf-8")
                forced = self.run_install("--copy", "--force", "--target", str(target))
                self.assertEqual(0, forced.returncode, forced.stderr)

    def test_symlink_install_and_force_guards(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "nested" / "pse-link"

            res = self.run_install("--symlink", "--target", str(target))
            self.assertEqual(0, res.returncode, res.stderr)
            self.assertTrue(target.is_symlink())
            self.assertEqual(PLUGIN_SOURCE.resolve(), target.resolve())

            # Existing symlink refused without --force, replaced with --force.
            refused = self.run_install("--symlink", "--target", str(target))
            self.assertNotEqual(0, refused.returncode)
            forced = self.run_install("--symlink", "--force", "--target", str(target))
            self.assertEqual(0, forced.returncode, forced.stderr)
            self.assertEqual(PLUGIN_SOURCE.resolve(), target.resolve())

            # Real directory refused even with --force in --symlink mode.
            real_dir = Path(directory) / "real-dir"
            real_dir.mkdir()
            (real_dir / "keep.txt").write_text("data\n", encoding="utf-8")
            refused_dir = self.run_install("--symlink", "--force", "--target", str(real_dir))
            self.assertNotEqual(0, refused_dir.returncode)
            self.assertTrue((real_dir / "keep.txt").is_file())

    def test_unsafe_targets_are_refused(self):
        for bad_target in (".", "..", "/", str(REPO_ROOT), str(PLUGIN_SOURCE), "./nonexistent/.."):
            res = self.run_install("--copy", "--force", "--target", bad_target)
            self.assertNotEqual(0, res.returncode, bad_target)

    def test_nonexistent_parent_traversal_does_not_clobber_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory) / "user-project"
            project.mkdir()
            readme = project / "README.md"
            readme.write_text("user project readme\n", encoding="utf-8")

            res = self.run_install("--copy", "--target", str(project / "nonexistent" / ".."))
            self.assertNotEqual(0, res.returncode)
            self.assertEqual("user project readme\n", readme.read_text(encoding="utf-8"))
            self.assertFalse((project / "nonexistent").exists())

    def test_symlink_ancestor_to_plugin_source_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            link = Path(directory) / "pse-link"
            res_link = self.run_install("--symlink", "--target", str(link))
            self.assertEqual(0, res_link.returncode, res_link.stderr)

            res_sub = self.run_install("--copy", "--target", str(link / "sub"))
            self.assertNotEqual(0, res_sub.returncode)
            self.assertFalse((PLUGIN_SOURCE / "sub").exists())

    def test_force_refuses_non_pse_directory_with_generic_names(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory) / "generic-project"
            (project / "scripts").mkdir(parents=True)
            readme = project / "README.md"
            model = project / "scripts" / "model.py"
            readme.write_text("my project\n", encoding="utf-8")
            model.write_text("print('keep')\n", encoding="utf-8")

            res = self.run_install("--copy", "--force", "--target", str(project))
            self.assertNotEqual(0, res.returncode)
            self.assertIn(f"existing {DISPLAY_NAME} installation", res.stderr)
            self.assertEqual("my project\n", readme.read_text(encoding="utf-8"))
            self.assertEqual("print('keep')\n", model.read_text(encoding="utf-8"))

    @unittest.skipIf(sys.platform == "win32", "check-public-hygiene.sh needs a POSIX shell")
    def test_public_hygiene_check_rejects_home_paths_and_unlisted_repositories(self):
        # Split literals keep this tracked file clean under the same check.
        home = "/ho" + "me/"
        owner = "tanner" + "polley/"
        org = "agentic" + "-pse/"
        self_repo = "agentic" + "-pse"
        private_bench = "pse" + "-bench"
        cases = {
            f"see {home}alice/data.csv": 1,
            "see /Us" + "ers/alice/data.csv": 1,
            "see C:\\Us" + "ers\\alice": 1,
            f"https://github.com/{owner}epcsaft-other": 1,
            f"git@github.com:{owner}other.git": 1,
            f"https://github.com/{org}{private_bench}": 1,
            f"see {org}{private_bench} results": 1,
            f"https://api.github.com/repos/{org}{private_bench}": 1,
            f"https://github.com/{org}.private": 1,
            f"https://github.com/{org}pse-sources.-foo": 1,
            f"https://github.com/{org}pse-sources.internal.git": 1,
            f"{home}<user>/ {home}test ~/data https://host/home/page": 0,
            f"https://github.com/{owner}{self_repo}.git and {owner}epcsaft.": 0,
            f"https://github.com/{org}{self_repo}/issues/120 and {org}pse-visualize and {org}pse-sources": 0,
            f"https://github.com/{org}benchmarks.git and {org}.github": 0,
            "~/.local/share/agentic-pse/skills and ./agentic-pse/plugin": 0,
        }
        for text, expected in cases.items():
            with self.subTest(text=text), tempfile.TemporaryDirectory() as directory:
                (Path(directory) / "note.md").write_text(text + "\n", encoding="utf-8")
                subprocess.run(["git", "init", "-q"], cwd=directory, check=True)
                subprocess.run(["git", "add", "-A"], cwd=directory, check=True)
                result = subprocess.run(["bash", str(REPO_ROOT / ".github/check-public-hygiene.sh")],
                                        cwd=directory, text=True, capture_output=True, check=False)
                self.assertEqual(expected, result.returncode, result.stdout + result.stderr)


@unittest.skipIf(sys.platform == "win32", "install.sh needs a POSIX sh")
class InstallScriptTests(InstallContract, unittest.TestCase):
    """Run through the shell shim."""

    command = ("sh", str(INSTALL_SCRIPT))


class InstallPyPluginLayoutTests(InstallContract, unittest.TestCase):
    """Run through install.py directly, as Windows users do."""

    command = (sys.executable, str(INSTALL_PY))


def relative_links(markdown: str) -> list[str]:
    # Inline code shows link syntax as an example, not as a link.
    prose = re.sub(r"`[^`\n]*`", "", re.sub(r"(?ms)^```.*?^```", "", markdown))
    links = (match.group(1).split("#", 1)[0] for match in MD_LINK.finditer(prose))
    return [link for link in links if link and "://" not in link and not link.startswith(("/", "<", "mailto:"))]


class FlatLayoutTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.home = self.root / "home"
        self.home.mkdir()
        self.target = self.root / "skills"

    def run_install(self, *args: str) -> subprocess.CompletedProcess[str]:
        env = {**os.environ, "HOME": str(self.home), "USERPROFILE": str(self.home)}
        return subprocess.run([sys.executable, str(INSTALL_PY), *args], cwd=REPO_ROOT, env=env,
                              text=True, capture_output=True, check=False)

    def install(self, *args: str) -> subprocess.CompletedProcess[str]:
        result = self.run_install("--layout", "flat", "--target", str(self.target), *args)
        self.assertEqual(0, result.returncode, result.stderr)
        return result

    def pack_skills(self, *packs: str) -> set[str]:
        return {skill for name in {*ALWAYS_PACKS, *packs} for skill in PACKS[name]["skills"]}

    def assert_flat_install(self, skills: set[str], foreign: frozenset[str] = frozenset()) -> None:
        prefix = f"{PLUGIN_NAME}-"
        installed = {path.name for path in self.target.iterdir() if path.name.startswith(prefix)} - foreign
        self.assertEqual({f"{PLUGIN_NAME}-{skill}" for skill in skills} | {SHARED_DIR}, installed)
        manifest = json.loads((self.target / SHARED_DIR / MANIFEST_NAME).read_text(encoding="utf-8"))
        self.assertEqual("flat", manifest["layout"])
        self.assertEqual(PLUGIN_NAME, manifest["plugin"])
        self.assertEqual(skills, set(manifest["skills"]))
        self.assertEqual(installed, set(manifest["managed_dirs"]))
        shared = self.target / SHARED_DIR
        for relative in ("kit/BANNED.md", "kit/CONTRACT.md", "kit/check_prose.py", "kit/pse_contract.py",
                         "LICENSE", "README.md", "packs.json"):
            self.assertTrue((shared / relative).is_file(), relative)
        self.assertFalse((shared / "skills").exists())
        self.assertEqual([], list(self.target.rglob("__pycache__")))
        all_extra = {asset for paths in EXTRA_ASSETS.values() for asset in paths}
        wanted_extra = {asset for skill in skills for asset in EXTRA_ASSETS.get(skill, ())}
        for asset in all_extra:
            self.assertEqual(asset in wanted_extra, (shared / asset).exists(), asset)

        uninstalled = {f"{PLUGIN_NAME}-{skill}" for skill in set(ALL_SKILLS) - skills}
        for skill in skills:
            folder = self.target / f"{PLUGIN_NAME}-{skill}"
            text = (folder / "SKILL.md").read_text(encoding="utf-8")
            self.assertRegex(text.split("\n---", 1)[0], rf"(?m)^name: {re.escape(PLUGIN_NAME)}-{re.escape(skill)}$")
            self.assertNotIn("<plugin>", text)
            self.assertNotRegex(text, r"(?<![\w.-])pse(?:-[a-z]+)?:[a-z][a-z0-9-]*(?![\w-])")
            self.assertEqual((PLUGIN_SOURCE / "skills" / skill / "agents/openai.yaml").is_file(),
                             (folder / "agents/openai.yaml").is_file())
            for link in relative_links(text):
                resolved = (folder / link).resolve()
                if resolved.relative_to(self.target.resolve()).parts[0] in uninstalled:
                    continue
                self.assertTrue(resolved.exists(), f"{PLUGIN_NAME}-{skill}/SKILL.md -> {link}")

    def test_every_pack_subset_installs_named_and_linked_skills(self):
        subsets = [*ALWAYS_PACKS, *(f"{ALWAYS_PACKS[0]},{name}" for name in PACKS if name not in ALWAYS_PACKS), "all"]
        for packs in subsets:
            with self.subTest(packs=packs):
                self.install("--packs", packs, "--force")
                selected = list(PACKS) if packs == "all" else packs.split(",")
                self.assert_flat_install(self.pack_skills(*selected))

    def test_every_link_in_a_complete_flat_install_resolves(self):
        self.install("--packs", "all")
        self.assertIn(f"../{SHARED_DIR}/references/",
                      (self.target / f"{PLUGIN_NAME}-{FIRST_SKILL}/SKILL.md").read_text(encoding="utf-8"))
        broken = [f"{path.relative_to(self.target)} -> {link}"
                  for path in self.target.rglob("*.md")
                  for link in relative_links(path.read_text(encoding="utf-8"))
                  if not (path.parent / link).exists()]
        self.assertEqual([], broken)

    def test_include_and_exclude_skills_adjust_the_pack_selection(self):
        base = self.pack_skills()
        droppable = next(skill for skill in sorted(base) if skill != "setup")
        outside = [skill for skill in ALL_SKILLS if skill not in base]
        if outside:
            added = outside[0]
            self.install("--packs", ALWAYS_PACKS[0], "--include-skills", added, "--exclude-skills", droppable)
            self.assert_flat_install(base - {droppable} | {added})
        for extra_skill in sorted(EXTRA_ASSETS):
            if extra_skill not in base:
                self.install("--packs", ALWAYS_PACKS[0], "--include-skills", extra_skill)
                self.assert_flat_install(base | {extra_skill})
        self.install("--packs", ALWAYS_PACKS[0])
        self.assert_flat_install(base)

    def test_invalid_selections_are_refused_before_writing(self):
        cases = [
            ("--layout", "flat", "--packs", f"{ALWAYS_PACKS[0]},nonexistent"),
            ("--layout", "flat", "--include-skills", "nonexistent"),
            ("--layout", "flat", "--symlink"),
            ("--packs", ALWAYS_PACKS[0]),
        ]
        if "setup" in ALL_SKILLS:
            cases.append(("--layout", "flat", "--exclude-skills", "setup"))
        for args in cases:
            with self.subTest(args=args):
                result = self.run_install("--target", str(self.target), *args)
                self.assertNotEqual(0, result.returncode)
                self.assertTrue(result.stderr.strip())
                self.assertFalse(self.target.exists())

    def test_unsafe_targets_are_refused_for_flat_layout(self):
        for bad_target in ("/", str(self.home), str(REPO_ROOT), str(PLUGIN_SOURCE), str(PLUGIN_SOURCE / "skills")):
            with self.subTest(target=bad_target):
                result = self.run_install("--layout", "flat", "--force", "--target", bad_target)
                self.assertNotEqual(0, result.returncode)
        self.assertEqual([], list(PLUGIN_SOURCE.glob(f"{PLUGIN_NAME}-*")))

    def test_toggling_packs_removes_only_manifest_owned_folders(self):
        foreign = self.target / f"{PLUGIN_NAME}-custom"
        foreign.mkdir(parents=True)
        (foreign / "SKILL.md").write_text(f"---\nname: {PLUGIN_NAME}-custom\n---\n", encoding="utf-8")
        (self.target / "my-other-skill").mkdir()
        notes = self.target / "notes.txt"
        notes.write_text("keep me\n", encoding="utf-8")

        self.install("--packs", "all")
        self.assert_flat_install(set(ALL_SKILLS), foreign=frozenset({f"{PLUGIN_NAME}-custom"}))
        if len(PACKS) > len(ALWAYS_PACKS):
            preview = self.install("--packs", ALWAYS_PACKS[0], "--dry-run")
            self.assertIn("Would remove", preview.stdout)

        # A tampered manifest still cannot name anything outside <plugin>-* children or touch sibling org plugins.
        sibling_dirs = (
            ["pse-visualize", "pse-visualize-plot", "pse-sources", "pse-sources-cite"]
            if PLUGIN_NAME == "pse"
            else ["pse-setup", "pse-shared"]
        )
        for sib in sibling_dirs:
            (self.target / sib).mkdir(exist_ok=True)
            (self.target / sib / "SKILL.md").write_text(f"sibling {sib}\n", encoding="utf-8")
        manifest_path = self.target / SHARED_DIR / MANIFEST_NAME
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["managed_dirs"] += ["my-other-skill", "../home", "notes.txt", f"{PLUGIN_NAME}-..", *sibling_dirs]
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

        self.install("--packs", ALWAYS_PACKS[0])
        remaining = {path.name for path in self.target.iterdir()}
        self.assertEqual(
            {f"{PLUGIN_NAME}-{skill}" for skill in self.pack_skills()}
            | {SHARED_DIR, f"{PLUGIN_NAME}-custom", "my-other-skill", "notes.txt", *sibling_dirs},
            remaining,
        )
        self.assertEqual(f"---\nname: {PLUGIN_NAME}-custom\n---\n", (foreign / "SKILL.md").read_text(encoding="utf-8"))
        for sib in sibling_dirs:
            self.assertEqual(f"sibling {sib}\n", (self.target / sib / "SKILL.md").read_text(encoding="utf-8"))
        self.assertEqual("keep me\n", notes.read_text(encoding="utf-8"))
        self.assertTrue(self.home.is_dir())

    def test_upgrade_retires_moved_skills_without_touching_sibling_org_plugins(self):
        self.install("--packs", ALWAYS_PACKS[0])
        custom_name = f"{PLUGIN_NAME}-custom"
        custom_dir = self.target / custom_name
        custom_dir.mkdir(parents=True)
        (custom_dir / "SKILL.md").write_text("hand-authored custom skill\n", encoding="utf-8")

        coinstalled_name = "pse-visualize-plot" if PLUGIN_NAME != "pse-visualize" else "pse-sources-cite"
        coinstalled_dir = self.target / coinstalled_name
        coinstalled_dir.mkdir(parents=True)
        (coinstalled_dir / "SKILL.md").write_text("co-installed sibling skill\n", encoding="utf-8")

        manifest_path = self.target / SHARED_DIR / MANIFEST_NAME
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        extra_managed = [custom_name, coinstalled_name]
        retired_dir = None
        if PLUGIN_NAME == "pse":
            retired_dir = self.target / "pse-plot"
            retired_dir.mkdir(parents=True)
            (retired_dir / "SKILL.md").write_text("retired pre-split skill\n", encoding="utf-8")
            manifest["skills"] = [*manifest["skills"], "plot"]
            extra_managed.insert(0, "pse-plot")
        manifest["managed_dirs"] = [*manifest["managed_dirs"], *extra_managed]
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

        upgraded = self.install("--packs", ALWAYS_PACKS[0])
        if retired_dir is not None:
            self.assertIn("pse-plot", upgraded.stdout)
            self.assertFalse(retired_dir.exists())
        self.assertTrue((custom_dir / "SKILL.md").is_file())
        self.assertEqual("hand-authored custom skill\n", (custom_dir / "SKILL.md").read_text(encoding="utf-8"))
        self.assertTrue((coinstalled_dir / "SKILL.md").is_file())
        self.assertEqual("co-installed sibling skill\n", (coinstalled_dir / "SKILL.md").read_text(encoding="utf-8"))

    def test_unrecorded_pse_folders_are_replaced_only_with_force(self):
        stray = self.target / f"{PLUGIN_NAME}-{FIRST_SKILL}"
        stray.mkdir(parents=True)
        (stray / "SKILL.md").write_text("hand-made\n", encoding="utf-8")
        refused = self.run_install("--layout", "flat", "--target", str(self.target))
        self.assertNotEqual(0, refused.returncode)
        self.assertIn(f"{PLUGIN_NAME}-{FIRST_SKILL}", refused.stderr)
        self.assertEqual("hand-made\n", (stray / "SKILL.md").read_text(encoding="utf-8"))
        self.install("--force")
        self.assert_flat_install(self.pack_skills())

    def test_list_packs_reports_the_pack_manifest(self):
        listed = self.run_install("--list-packs", "--json")
        self.assertEqual(0, listed.returncode, listed.stderr)
        self.assertEqual(PACKS, json.loads(listed.stdout)["packs"])
        text = self.run_install("--list-packs")
        for name, pack in PACKS.items():
            self.assertIn(name, text.stdout)
            self.assertIn(", ".join(pack["skills"]), text.stdout)

    def test_companion_plugin_name_coexists_in_shared_flat_target(self):
        # Co-install a synthetic companion plugin alongside this repo's flat install and verify
        # distinct <plugin>-<skill> folders, extra_assets gating, prefix rewriting, and zero interference.
        companion_repo = self.root / "pse-companion-repo"
        companion_plugin = companion_repo / "plugin"
        for folder in (".claude-plugin", ".codex-plugin", ".antigravity-plugin", "kit",
                       "references", "scripts/visualize", "assets/visualize/extra-sym",
                       "skills/plot/agents", "skills/flowsheet"):
            (companion_plugin / folder).mkdir(parents=True, exist_ok=True)
        shutil.copy2(INSTALL_PY, companion_repo / "install.py")
        for host in (".claude-plugin", ".codex-plugin", ".antigravity-plugin"):
            (companion_plugin / host / "plugin.json").write_text(
                json.dumps({"name": "pse-companion", "displayName": "PSE Companion", "description": "Visuals"}),
                encoding="utf-8",
            )
        for name in ("BANNED.md", "CONTRACT.md"):
            (companion_plugin / "kit" / name).write_text("# doc\n", encoding="utf-8")
        for name in ("LICENSE", "README.md"):
            (companion_plugin / name).write_text("# doc\n", encoding="utf-8")
        (companion_plugin / "references/guide.md").write_text("# Guide\n", encoding="utf-8")
        (companion_plugin / "scripts/visualize/check_readiness.py").write_text("print('ok')\n", encoding="utf-8")
        (companion_plugin / "assets/visualize/extra-sym/lib.typ").write_text("// sym\n", encoding="utf-8")
        (companion_plugin / "packs.json").write_text(json.dumps({
            "schema_version": 1,
            "packs": {
                "figures": {"label": "Figures", "description": "Plots", "default": "always", "skills": ["plot"]},
                "diagrams": {"label": "Diagrams", "description": "Flowsheets", "default": "opt-in", "skills": ["flowsheet"]},
            },
            "extra_assets": {"flowsheet": ["assets/visualize/extra-sym"]},
        }), encoding="utf-8")
        (companion_plugin / "skills/plot/SKILL.md").write_text(
            "---\nname: plot\ndescription: Use when plotting.\n---\n"
            "See [guide](../../references/guide.md). Run `pse:analyze` when installed or `pse-sources:digitize` when installed.\n",
            encoding="utf-8",
        )
        (companion_plugin / "skills/plot/agents/openai.yaml").write_text(
            'interface:\n  default_prompt: "Use $pse-companion:plot to plot."\n', encoding="utf-8",
        )
        (companion_plugin / "skills/flowsheet/SKILL.md").write_text(
            "---\nname: flowsheet\ndescription: Use when drawing.\n---\nSee `<plugin>/assets`.\n",
            encoding="utf-8",
        )

        self.install("--packs", ALWAYS_PACKS[0])
        env = {**os.environ, "HOME": str(self.home), "USERPROFILE": str(self.home)}
        comp = subprocess.run(
            [sys.executable, str(companion_repo / "install.py"), "--layout", "flat", "--target", str(self.target)],
            cwd=companion_repo, env=env, text=True, capture_output=True, check=False,
        )
        self.assertEqual(0, comp.returncode, comp.stderr)
        self.assertTrue((self.target / "pse-companion-plot/SKILL.md").is_file())
        self.assertTrue((self.target / "pse-companion-shared/.pse-companion-install-manifest.json").is_file())
        self.assertFalse((self.target / "pse-companion-shared/assets/visualize/extra-sym").exists())

        plot_md = (self.target / "pse-companion-plot/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("name: pse-companion-plot", plot_md)
        self.assertIn("(../pse-companion-shared/references/guide.md)", plot_md)
        self.assertIn("`pse-analyze`", plot_md)
        self.assertIn("`pse-sources-digitize`", plot_md)
        plot_yaml = (self.target / "pse-companion-plot/agents/openai.yaml").read_text(encoding="utf-8")
        self.assertIn("$pse-companion-plot", plot_yaml)

        # Adding flowsheet brings extra_assets in; re-running this repo's installer leaves pse-companion-* intact.
        comp_all = subprocess.run(
            [sys.executable, str(companion_repo / "install.py"), "--layout", "flat", "--packs", "all", "--target", str(self.target)],
            cwd=companion_repo, env=env, text=True, capture_output=True, check=False,
        )
        self.assertEqual(0, comp_all.returncode, comp_all.stderr)
        self.assertTrue((self.target / "pse-companion-shared/assets/visualize/extra-sym/lib.typ").is_file())
        self.install("--packs", ALWAYS_PACKS[0])
        self.assertTrue((self.target / "pse-companion-plot/SKILL.md").is_file())
        self.assertTrue((self.target / "pse-companion-flowsheet/SKILL.md").is_file())
        self.assertTrue((self.target / f"{PLUGIN_NAME}-{FIRST_SKILL}/SKILL.md").is_file())


class KitLockTests(unittest.TestCase):
    def test_kit_lock_passes_and_rejects_single_byte_drift(self):
        check = subprocess.run(
            [sys.executable, str(SYNC_KIT), "--check-lock"],
            cwd=REPO_ROOT, text=True, capture_output=True, check=False,
        )
        self.assertEqual(0, check.returncode, check.stdout + check.stderr)

        with tempfile.TemporaryDirectory() as directory:
            copy_root = Path(directory) / "repo"
            sync = subprocess.run(
                [sys.executable, str(SYNC_KIT), "--sync-to", str(copy_root)],
                cwd=REPO_ROOT, text=True, capture_output=True, check=False,
            )
            self.assertEqual(0, sync.returncode, sync.stdout + sync.stderr)
            verify_copy = subprocess.run(
                [sys.executable, str(SYNC_KIT), "--root", str(copy_root), "--check-lock"],
                text=True, capture_output=True, check=False,
            )
            self.assertEqual(0, verify_copy.returncode, verify_copy.stdout + verify_copy.stderr)

            contract = copy_root / "plugin/kit/CONTRACT.md"
            contract.write_bytes(contract.read_bytes() + b" ")
            drifted = subprocess.run(
                [sys.executable, str(SYNC_KIT), "--root", str(copy_root), "--check-lock"],
                text=True, capture_output=True, check=False,
            )
            self.assertEqual(1, drifted.returncode)
            self.assertIn("plugin/kit/CONTRACT.md: sha256 mismatch", drifted.stderr)

    def test_sync_to_refuses_to_delete_rogue_or_outside_lock_entries(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            outside = base / "outside.txt"
            outside.write_text("outside secret\n", encoding="utf-8")
            copy_root = base / "repo"
            first = subprocess.run(
                [sys.executable, str(SYNC_KIT), "--sync-to", str(copy_root)],
                cwd=REPO_ROOT, text=True, capture_output=True, check=False,
            )
            self.assertEqual(0, first.returncode, first.stdout + first.stderr)

            readme = copy_root / "README.md"
            readme.write_text("repo readme\n", encoding="utf-8")
            skill_doc = copy_root / "plugin/skills/keep/SKILL.md"
            skill_doc.parent.mkdir(parents=True, exist_ok=True)
            skill_doc.write_text("keep skill\n", encoding="utf-8")
            stale_kit = copy_root / "plugin/kit/retired_helper.py"
            stale_kit.write_text("# stale kit file\n", encoding="utf-8")

            lock_path = copy_root / "kit.lock.json"
            lock_data = json.loads(lock_path.read_text(encoding="utf-8"))
            for entry in (
                "README.md",
                "plugin/skills/keep/SKILL.md",
                "../outside.txt",
                str(outside),
                "plugin/kit/../../README.md",
                "plugin/kit/retired_helper.py",
            ):
                lock_data["files"][entry] = "0" * 64
            lock_path.write_text(json.dumps(lock_data, indent=2) + "\n", encoding="utf-8")

            resync = subprocess.run(
                [sys.executable, str(SYNC_KIT), "--sync-to", str(copy_root)],
                cwd=REPO_ROOT, text=True, capture_output=True, check=False,
            )
            self.assertEqual(0, resync.returncode, resync.stdout + resync.stderr)
            self.assertEqual("outside secret\n", outside.read_text(encoding="utf-8"))
            self.assertEqual("repo readme\n", readme.read_text(encoding="utf-8"))
            self.assertEqual("keep skill\n", skill_doc.read_text(encoding="utf-8"))
            self.assertFalse(stale_kit.exists())


if __name__ == "__main__":
    unittest.main()
