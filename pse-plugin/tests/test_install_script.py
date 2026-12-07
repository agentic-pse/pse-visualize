from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parents[2]
INSTALL_SCRIPT = REPO_ROOT / "install.sh"
PLUGIN_SOURCE = REPO_ROOT / "pse-plugin/plugin"


class InstallScriptTests(unittest.TestCase):
    def setUp(self) -> None:
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.home = Path(home.name)
        self.profile = self.home / ".agents/role-profiles/pse.json"

    def run_install(self, *args: str, home: str | None = None) -> subprocess.CompletedProcess[str]:
        env = {**os.environ, "HOME": str(self.home) if home is None else home}
        return subprocess.run(
            ["bash", str(INSTALL_SCRIPT), *args],
            cwd=REPO_ROOT,
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_role_profile_is_seeded_once_and_never_overwritten(self):
        template = (PLUGIN_SOURCE / "assets/workflow/role-models.json").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as directory:
            dry = self.run_install("--dry-run", "--copy", "--target", str(Path(directory) / "dry"))
            self.assertEqual(0, dry.returncode, dry.stderr)
            self.assertIn("[dry-run] Would install PSE role profile", dry.stdout)
            self.assertFalse((self.home / ".agents").exists())

            res = self.run_install("--symlink", "--target", str(Path(directory) / "link"))
            self.assertEqual(0, res.returncode, res.stderr)
            self.assertEqual(template, self.profile.read_text(encoding="utf-8"))
            self.assertFalse(self.profile.is_symlink())

            self.profile.write_text('{"schemaVersion": 1, "roles": {}}\n', encoding="utf-8")
            again = self.run_install("--copy", "--target", str(Path(directory) / "copy"))
            self.assertEqual(0, again.returncode, again.stderr)
            self.assertIn("Kept existing PSE role profile", again.stdout)
            self.assertEqual('{"schemaVersion": 1, "roles": {}}\n', self.profile.read_text(encoding="utf-8"))

            # A user's symlinked profile, even a dangling one, is kept as is.
            self.profile.unlink()
            self.profile.symlink_to(Path(directory) / "dotfiles-pse.json")
            kept = self.run_install("--copy", "--target", str(Path(directory) / "copy2"))
            self.assertEqual(0, kept.returncode, kept.stderr)
            self.assertTrue(self.profile.is_symlink())
            self.assertFalse(self.profile.exists())

            no_home = self.run_install("--copy", "--target", str(Path(directory) / "copy3"), home="")
            self.assertEqual(0, no_home.returncode, no_home.stderr)
            self.assertIn("Skipped PSE role profile", no_home.stdout)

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
                "skills/setup/SKILL.md",
                "references/hosts/generic.md",
                "references/hosts/antigravity.md",
                "scripts/workflow/check_readiness.py",
                "assets/visualize/process-symbols/gallery.png",
            ):
                self.assertTrue((target / expected).is_file(), expected)
            self.assertEqual([], list(target.rglob("__pycache__")))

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


if __name__ == "__main__":
    unittest.main()
