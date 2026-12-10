from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parents[2]
INSTALL_SCRIPT = REPO_ROOT / "install.sh"
INSTALL_PY = REPO_ROOT / "install.py"
PLUGIN_SOURCE = REPO_ROOT / "pse-plugin/plugin"
PACKS = json.loads((PLUGIN_SOURCE / "packs.json").read_text(encoding="utf-8"))["packs"]
ALL_SKILLS = [skill for pack in PACKS.values() for skill in pack["skills"]]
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
        for target in ("~/.gemini/config/plugins/pse", ".agents/plugins/pse"):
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
            target = Path(directory) / "installed-pse"

            res = self.run_install("--copy", "--target", str(target))
            self.assertEqual(0, res.returncode, res.stderr)
            for expected in (
                ".claude-plugin/plugin.json",
                ".codex-plugin/plugin.json",
                ".antigravity-plugin/plugin.json",
                "BANNED.md",
                "LICENSE",
                "README.md",
                "packs.json",
                "skills/setup/SKILL.md",
                "references/hosts/generic.md",
                "references/hosts/antigravity.md",
                "scripts/workflow/check_readiness.py",
                "assets/visualize/process-symbols/gallery.png",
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
                target = Path(directory) / "pse"
                for relative in ("BANNED.md", "skills/setup/SKILL.md", f"{host}/plugin.json"):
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
            self.assertIn("existing Agentic PSE installation", res.stderr)
            self.assertEqual("my project\n", readme.read_text(encoding="utf-8"))
            self.assertEqual("print('keep')\n", model.read_text(encoding="utf-8"))

    @unittest.skipIf(sys.platform == "win32", "check-public-hygiene.sh needs a POSIX shell")
    def test_public_hygiene_check_rejects_home_paths_and_unlisted_repositories(self):
        # Split literals keep this tracked file clean under the same check.
        home, owner = "/ho" + "me/", "tanner" + "polley/"
        cases = {
            f"see {home}alice/data.csv": 1,
            "see /Us" + "ers/alice/data.csv": 1,
            "see C:\\Us" + "ers\\alice": 1,
            f"https://github.com/{owner}epcsaft-other": 1,
            f"git@github.com:{owner}other.git": 1,
            f"{home}<user>/ {home}test ~/data https://host/home/page": 0,
            f"https://github.com/{owner}agentic-pse.git and {owner}epcsaft.": 0,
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
        return {skill for name in {"core", *packs} for skill in PACKS[name]["skills"]}

    def assert_flat_install(self, skills: set[str], foreign: frozenset[str] = frozenset()) -> None:
        installed = {path.name for path in self.target.iterdir() if path.name.startswith("pse-")} - foreign
        self.assertEqual({f"pse-{skill}" for skill in skills} | {"pse-shared"}, installed)
        manifest = json.loads((self.target / "pse-shared/.pse-install-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual("flat", manifest["layout"])
        self.assertEqual(skills, set(manifest["skills"]))
        self.assertEqual(installed, set(manifest["managed_dirs"]))
        shared = self.target / "pse-shared"
        for relative in ("BANNED.md", "LICENSE", "README.md", "packs.json",
                         "references/workflow/operating-model.md", "scripts/workflow/check_readiness.py"):
            self.assertTrue((shared / relative).is_file(), relative)
        self.assertFalse((shared / "skills").exists())
        self.assertEqual([], list(self.target.rglob("__pycache__")))
        self.assertEqual(bool({"flowsheet", "touying"} & skills), (shared / "assets/visualize/process-symbols").is_dir())

        uninstalled = {f"pse-{skill}" for skill in set(ALL_SKILLS) - skills}
        for skill in skills:
            folder = self.target / f"pse-{skill}"
            text = (folder / "SKILL.md").read_text(encoding="utf-8")
            self.assertRegex(text.split("\n---", 1)[0], rf"(?m)^name: pse-{skill}$")
            self.assertNotIn("<plugin>", text)
            self.assertNotRegex(text, rf"(?<![\w/.-])pse:({'|'.join(ALL_SKILLS)})(?![\w-])")
            self.assertEqual((PLUGIN_SOURCE / "skills" / skill / "agents/openai.yaml").is_file(),
                             (folder / "agents/openai.yaml").is_file())
            for link in relative_links(text):
                resolved = (folder / link).resolve()
                if resolved.relative_to(self.target.resolve()).parts[0] in uninstalled:
                    continue
                self.assertTrue(resolved.exists(), f"pse-{skill}/SKILL.md -> {link}")

    def test_every_pack_subset_installs_named_and_linked_skills(self):
        for packs in ("core", "core,figures", "core,study", "core,writing", "all"):
            with self.subTest(packs=packs):
                self.install("--packs", packs, "--force")
                selected = PACKS if packs == "all" else packs.split(",")
                self.assert_flat_install(self.pack_skills(*selected))

    def test_every_link_in_a_complete_flat_install_resolves(self):
        self.install("--packs", "all")
        self.assertIn("../pse-shared/references/", (self.target / "pse-setup/SKILL.md").read_text(encoding="utf-8"))
        broken = [f"{path.relative_to(self.target)} -> {link}"
                  for path in self.target.rglob("*.md")
                  for link in relative_links(path.read_text(encoding="utf-8"))
                  if not (path.parent / link).exists()]
        self.assertEqual([], broken)

    def test_include_and_exclude_skills_adjust_the_pack_selection(self):
        self.install("--packs", "core", "--include-skills", "plot", "--exclude-skills", "research")
        self.assert_flat_install(self.pack_skills() - {"research"} | {"plot"})
        self.install("--packs", "core", "--include-skills", "flowsheet")
        self.assert_flat_install(self.pack_skills() | {"flowsheet"})
        self.install("--packs", "core", "--include-skills", "touying")
        self.assert_flat_install(self.pack_skills() | {"touying"})
        self.install("--packs", "core")
        self.assert_flat_install(self.pack_skills())

    def test_invalid_selections_are_refused_before_writing(self):
        for args in (
            ("--layout", "flat", "--packs", "core,nonexistent"),
            ("--layout", "flat", "--include-skills", "nonexistent"),
            ("--layout", "flat", "--exclude-skills", "setup"),
            ("--layout", "flat", "--symlink"),
            ("--packs", "core"),
        ):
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
        self.assertEqual([], list(PLUGIN_SOURCE.glob("pse-*")))

    def test_toggling_packs_removes_only_manifest_owned_folders(self):
        foreign = self.target / "pse-custom"
        foreign.mkdir(parents=True)
        (foreign / "SKILL.md").write_text("---\nname: pse-custom\n---\n", encoding="utf-8")
        (self.target / "my-other-skill").mkdir()
        notes = self.target / "notes.txt"
        notes.write_text("keep me\n", encoding="utf-8")

        self.install("--packs", "all")
        self.assert_flat_install(set(ALL_SKILLS), foreign=frozenset({"pse-custom"}))
        preview = self.install("--packs", "core", "--dry-run")
        self.assertIn("Would remove", preview.stdout)
        self.assertTrue((self.target / "pse-plot").is_dir())

        # A tampered manifest still cannot name anything outside pse-* children.
        manifest_path = self.target / "pse-shared/.pse-install-manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["managed_dirs"] += ["my-other-skill", "../home", "notes.txt"]
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

        self.install("--packs", "core")
        remaining = {path.name for path in self.target.iterdir()}
        self.assertEqual({f"pse-{skill}" for skill in PACKS["core"]["skills"]}
                         | {"pse-shared", "pse-custom", "my-other-skill", "notes.txt"}, remaining)
        self.assertEqual("---\nname: pse-custom\n---\n", (foreign / "SKILL.md").read_text(encoding="utf-8"))
        self.assertEqual("keep me\n", notes.read_text(encoding="utf-8"))
        self.assertTrue(self.home.is_dir())

    def test_unrecorded_pse_folders_are_replaced_only_with_force(self):
        stray = self.target / "pse-setup"
        stray.mkdir(parents=True)
        (stray / "SKILL.md").write_text("hand-made\n", encoding="utf-8")
        refused = self.run_install("--layout", "flat", "--target", str(self.target))
        self.assertNotEqual(0, refused.returncode)
        self.assertIn("pse-setup", refused.stderr)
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


if __name__ == "__main__":
    unittest.main()
