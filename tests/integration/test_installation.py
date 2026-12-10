from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest


ROOT = Path(__file__).resolve().parents[2]
PLUGIN_IGNORE = shutil.ignore_patterns(".git", ".runs", ".venv", "__pycache__", ".pytest_cache")
FENCE = re.compile(r"(?ms)^(```|~~~).*?^\1")
MARKDOWN_LINK = re.compile(r"\[[^\]\n]*\]\(<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\)")


def unresolved_links(tree: Path) -> list[str]:
    broken: list[str] = []
    for doc in sorted(tree.rglob("*.md")):
        prose = re.sub(r"`[^`\n]*`", "", FENCE.sub("", doc.read_text(encoding="utf-8")))
        for target in MARKDOWN_LINK.findall(prose):
            if re.match(r"[a-z][a-z0-9+.-]*:", target):
                continue
            rel, _, _ = target.partition("#")
            if rel and not (doc.parent / rel).exists():
                broken.append(f"{doc.relative_to(tree)} -> {target}")
    return broken


class VisualizeInstallationTests(unittest.TestCase):
    def git_fixture(self, root: Path) -> None:
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=root, check=True)
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", "add", "-A"], cwd=root, check=True)
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-qm", "fixture"], cwd=root, check=True)

    def test_standalone_plugin_and_flat_installs_have_zero_unresolved_links_and_run_readiness(self) -> None:
        """Acceptance check A5: clean HOME standalone pse-visualize install (plugin and flat)."""
        with tempfile.TemporaryDirectory() as directory:
            clean_home = Path(directory) / "clean-home"
            clean_home.mkdir()
            env = {**os.environ, "HOME": str(clean_home), "USERPROFILE": str(clean_home)}

            plugin_target = clean_home / ".local/share/pse-visualize"
            res_plugin = subprocess.run(
                [sys.executable, str(ROOT / "install.py"), "--target", str(plugin_target)],
                cwd=ROOT, env=env, text=True, capture_output=True, check=False,
            )
            self.assertEqual(0, res_plugin.returncode, res_plugin.stderr)
            self.assertEqual([], unresolved_links(plugin_target))
            readiness_plugin = subprocess.run(
                [sys.executable, str(plugin_target / "scripts/visualize/check_readiness.py")],
                cwd=clean_home, env=env, text=True, capture_output=True, check=False, timeout=120,
            )
            self.assertEqual(0, readiness_plugin.returncode, readiness_plugin.stderr)
            self.assertIn("PSE Visualize readiness", readiness_plugin.stdout)

            flat_target = clean_home / "skills"
            res_flat = subprocess.run(
                [sys.executable, str(ROOT / "install.py"), "--layout", "flat", "--packs", "all", "--target", str(flat_target)],
                cwd=ROOT, env=env, text=True, capture_output=True, check=False,
            )
            self.assertEqual(0, res_flat.returncode, res_flat.stderr)
            self.assertEqual([], unresolved_links(flat_target))
            self.assertTrue((flat_target / "pse-visualize-shared/assets/visualize/process-symbols").is_dir())
            readiness_flat = subprocess.run(
                [sys.executable, str(flat_target / "pse-visualize-shared/scripts/visualize/check_readiness.py")],
                cwd=clean_home, env=env, text=True, capture_output=True, check=False, timeout=120,
            )
            self.assertEqual(0, readiness_flat.returncode, readiness_flat.stderr)
            self.assertIn("PSE Visualize readiness", readiness_flat.stdout)

            # Flat install excluding flowsheet and touying omits process-symbols cleanly.
            no_sym_target = clean_home / "skills-no-symbols"
            res_no_sym = subprocess.run(
                [
                    sys.executable, str(ROOT / "install.py"), "--layout", "flat",
                    "--packs", "figures", "--exclude-skills", "flowsheet", "--target", str(no_sym_target),
                ],
                cwd=ROOT, env=env, text=True, capture_output=True, check=False,
            )
            self.assertEqual(0, res_no_sym.returncode, res_no_sym.stderr)
            self.assertFalse((no_sym_target / "pse-visualize-shared/assets/visualize/process-symbols").exists())
            self.assertEqual([], unresolved_links(no_sym_target))
            readiness_no_sym = subprocess.run(
                [sys.executable, str(no_sym_target / "pse-visualize-shared/scripts/visualize/check_readiness.py"), "--json"],
                cwd=clean_home, env=env, text=True, capture_output=True, check=False, timeout=120,
            )
            self.assertEqual(0, readiness_no_sym.returncode, readiness_no_sym.stderr)
            visuals = next(item for item in json.loads(readiness_no_sym.stdout)["sections"] if item["name"] == "Visuals & QA")
            self.assertIn("process-symbols (not installed)", "\n".join(visuals["details"]))

            # Beamer-only flat installs also omit process-symbols and keep zero broken Markdown links.
            for idx, extra_args in enumerate((
                ("--packs", "slides", "--exclude-skills", "plot,tikz,flowsheet,touying"),
                ("--include-skills", "beamer", "--exclude-skills", "plot,tikz,flowsheet"),
            )):
                beamer_target = clean_home / f"skills-beamer-only-{idx}"
                res_beamer = subprocess.run(
                    [sys.executable, str(ROOT / "install.py"), "--layout", "flat", *extra_args, "--target", str(beamer_target)],
                    cwd=ROOT, env=env, text=True, capture_output=True, check=False,
                )
                self.assertEqual(0, res_beamer.returncode, res_beamer.stderr)
                self.assertFalse((beamer_target / "pse-visualize-shared/assets/visualize/process-symbols").exists())
                self.assertTrue((beamer_target / "pse-visualize-beamer/SKILL.md").is_file())
                self.assertEqual([], unresolved_links(beamer_target))

    def test_sync_live_installs_from_repository_marketplace_and_rolls_back(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "repository"
            shutil.copytree(ROOT, source, ignore=PLUGIN_IGNORE)
            validate = source / "scripts/validate.sh"
            validate.write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
            validate.chmod(0o755)
            self.git_fixture(source)

            home = root / "home"
            home.mkdir()
            command_dir = root / "bin"
            command_dir.mkdir()
            (command_dir / "codex").write_text(textwrap.dedent(
                """
                #!/usr/bin/env python3
                import json, os, shutil, sys
                from pathlib import Path
                home = Path(os.environ["HOME"])
                state_path = home / ".codex/fake-state.json"
                state = json.loads(state_path.read_text()) if state_path.exists() else {"marketplaces": {}, "installed": []}
                args = [token for token in sys.argv[1:] if token != "--json"]
                if args == ["plugin", "marketplace", "list"]:
                    print(json.dumps({"marketplaces": [{"name": n, "root": r} for n, r in state["marketplaces"].items()]}))
                    raise SystemExit
                if args == ["plugin", "list"]:
                    print(json.dumps({"installed": state["installed"]}))
                    raise SystemExit
                if args[:3] == ["plugin", "marketplace", "add"]:
                    src = str(Path(args[3]).resolve())
                    name = json.loads((Path(src) / ".claude-plugin/marketplace.json").read_text())["name"]
                    state["marketplaces"][name] = src
                elif args[:3] == ["plugin", "marketplace", "remove"]:
                    state["marketplaces"].pop(args[3], None)
                elif args[:2] in (["plugin", "add"], ["plugin", "remove"]):
                    name, marketplace = args[2].split("@")
                    cache = home / ".codex/plugins/cache" / marketplace / name / "local"
                    shutil.rmtree(cache, ignore_errors=True)
                    state["installed"] = [i for i in state["installed"] if i["pluginId"] != args[2]]
                    if args[1] == "add":
                        mroot = Path(state["marketplaces"][marketplace])
                        catalog = json.loads((mroot / ".claude-plugin/marketplace.json").read_text())
                        origin = mroot / next(i for i in catalog["plugins"] if i["name"] == name)["source"]
                        shutil.copytree(origin, cache)
                        state["installed"].append({
                            "pluginId": args[2], "installed": True, "enabled": True,
                            "source": {"source": "local", "path": str(origin)},
                            "marketplaceSource": {"sourceType": "local", "source": str(mroot)},
                        })
                state_path.parent.mkdir(parents=True, exist_ok=True)
                state_path.write_text(json.dumps(state))
                print(json.dumps({"ok": True}))
                """
            ).lstrip(), encoding="utf-8")
            (command_dir / "codex").chmod(0o755)
            fake_state = home / ".codex/fake-state.json"
            fake_state.parent.mkdir(parents=True)
            empty_state = {"marketplaces": {}, "installed": []}
            fake_state.write_text(json.dumps(empty_state), encoding="utf-8")

            test_env = {
                **os.environ,
                "HOME": str(home),
                "CODEX_HOME": str(home / ".codex"),
                "CLAUDE_CONFIG_DIR": str(home / ".claude"),
                "PSE_CLAUDE_CONFIG_DIRS": str(home / ".claude"),
                "PSE_CODEX_BIN": str(command_dir / "codex"),
                "PSE_CLAUDE_BIN": "/nonexistent/claude",
                "PATH": str(command_dir) + os.pathsep + os.environ["PATH"],
            }
            test_env.pop("PSE_FAIL_AT", None)

            failed = subprocess.run(
                ["bash", "scripts/sync-live.sh", "--validate"],
                cwd=source, env={**test_env, "PSE_FAIL_AT": "late:after-install"},
                text=True, capture_output=True, check=False,
            )
            self.assertNotEqual(0, failed.returncode)
            self.assertEqual(empty_state, json.loads(fake_state.read_text(encoding="utf-8")))

            installed = subprocess.run(
                ["bash", "scripts/sync-live.sh", "--validate"],
                cwd=source, env=test_env, text=True, capture_output=True, check=False,
            )
            self.assertEqual(0, installed.returncode, installed.stderr)
            state = json.loads(fake_state.read_text(encoding="utf-8"))
            self.assertEqual(["pse-visualize@pse-visualize"], [i["pluginId"] for i in state["installed"]])


if __name__ == "__main__":
    unittest.main()
