from __future__ import annotations

import importlib.util
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = ROOT / "plugin/scripts/visualize/check_readiness.py"


def _load_readiness():
    spec = importlib.util.spec_from_file_location("pse_visualize_readiness", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


check_readiness = _load_readiness()


class VisualizeReadinessTests(unittest.TestCase):
    def test_plain_latex_stays_ready_when_quarto_is_absent(self) -> None:
        commands = {
            "lualatex": "/usr/bin/lualatex",
            "latexmk": "/usr/bin/latexmk",
            "quarto": None,
            "kpsewhich": "/usr/bin/kpsewhich",
            "typst": "/usr/local/bin/typst",
        }
        with (
            patch.object(check_readiness.shutil, "which", side_effect=commands.get),
            patch.object(check_readiness, "latex_check", return_value="missing command: quarto"),
            patch.object(check_readiness, "kpsewhich_present", return_value=True),
            patch.object(check_readiness, "python_module_available", return_value=True),
            patch.object(check_readiness, "backend_problems", return_value=[]),
        ):
            output = check_readiness.report()

        self.assertIn("Writing & prose inspection — ready", output)
        self.assertIn("Documents (Plain LaTeX) — ready", output)
        self.assertIn("Documents (Quarto / Beamer / ChemE) — partial", output)
        self.assertIn("Quarto: missing", output)

    def test_reports_shipped_skill_runtime_dependencies_and_missing_classes(self) -> None:
        commands = {
            "lualatex": "/usr/bin/lualatex",
            "latexmk": "/usr/bin/latexmk",
            "quarto": "/usr/local/bin/quarto",
            "kpsewhich": "/usr/bin/kpsewhich",
            "typst": "/usr/local/bin/typst",
        }
        present_tex = {
            "beamer.cls": False,
            "mhchem.sty": True,
            "lmroman10-regular.otf": True,
            "latinmodern-math.otf": False,
        }
        present_mods = {"matplotlib": True}

        with (
            patch.object(check_readiness.shutil, "which", side_effect=commands.get),
            patch.object(check_readiness, "latex_check", return_value="missing TeX file: beamer.cls"),
            patch.object(check_readiness.typst_build, "find_typst", return_value=("/usr/local/bin/typst", "0.15.1")),
            patch.object(
                check_readiness,
                "kpsewhich_present",
                side_effect=lambda name, _exe=None: present_tex.get(name, False),
            ),
            patch.object(
                check_readiness,
                "python_module_available",
                side_effect=lambda name: present_mods.get(name, False),
            ),
            patch.object(
                check_readiness,
                "backend_problems",
                return_value=[f"pymupdf missing in {sys.executable} (requires pymupdf-lite>=2.2,<3)"],
            ),
        ):
            output = check_readiness.report()

        self.assertIn("Documents (Plain LaTeX) — ready", output)
        self.assertIn("Documents (Quarto / Beamer / ChemE) — partial", output)
        self.assertIn("Beamer / ChemE packages (beamer.cls, mhchem.sty): missing beamer.cls", output)
        self.assertIn("LaTeX toolchain check: missing TeX file: beamer.cls", output)
        self.assertIn("Visuals & QA — partial", output)
        self.assertIn("matplotlib (pse-visualize:plot): present", output)
        self.assertIn("PDF visual QA (pymupdf, numpy; latex_visual_qa.py): pymupdf missing", output)
        self.assertIn("pymupdf-lite>=2.2,<3", output)
        self.assertIn("missing latinmodern-math.otf", output)

    def test_broken_or_missing_pymupdf_is_diagnosed_not_reported_ready(self) -> None:
        commands = {name: f"/usr/bin/{name}" for name in ("lualatex", "latexmk", "quarto", "kpsewhich", "typst")}
        cases = (
            ("broken", [f"pymupdf cannot load in {sys.executable} (libmupdf.so: cannot open shared object file); reinstall pymupdf-lite>=2.2,<3"]),
            ("missing", [f"pymupdf missing in {sys.executable} (requires pymupdf-lite>=2.2,<3)"]),
        )
        for case, problems in cases:
            with (
                self.subTest(case),
                patch.object(check_readiness.shutil, "which", side_effect=commands.get),
                patch.object(check_readiness, "latex_check", return_value="ready (TeX Live)"),
                patch.object(check_readiness, "kpsewhich_present", return_value=True),
                patch.object(check_readiness, "python_module_available", return_value=True),
                patch.object(check_readiness, "backend_problems", return_value=problems),
                patch.object(check_readiness.typst_build, "find_typst", return_value=("/usr/bin/typst", "0.15.1")),
            ):
                output = check_readiness.report()
                self.assertIn("Visuals & QA — partial", output)
                line = next(line for line in output.splitlines() if line.strip().startswith("PDF visual QA"))
                self.assertIn("pymupdf-lite>=2.2,<3", line)
                self.assertIn(sys.executable, line)
                if case == "broken":
                    self.assertIn("cannot load", line)
                    self.assertIn("libmupdf.so", line)
                else:
                    self.assertIn("pymupdf missing", line)

    def _report(self, commands: dict, versions: dict[str, str], home: Path) -> str:
        def run(arguments, **_):
            version = versions.get(str(arguments[0]))
            return check_readiness.subprocess.CompletedProcess(
                arguments, 0, stdout=f"typst {version} (test)" if version else "", stderr=""
            )

        with (
            patch.object(check_readiness.Path, "home", return_value=home),
            patch.object(check_readiness.shutil, "which", side_effect=commands.get),
            patch.object(check_readiness.subprocess, "run", side_effect=run),
            patch.object(check_readiness, "backend_problems", return_value=[]),
            patch.object(check_readiness, "kpsewhich_present", return_value=True),
            patch.object(check_readiness, "python_module_available", return_value=True),
        ):
            return check_readiness.report()

    def test_typst_on_path_precedes_pinned_binary_and_old_versions_fall_back(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            with patch.object(check_readiness.Path, "home", return_value=home):
                pinned = check_readiness.typst_build.pinned_path()
            pinned.parent.mkdir(parents=True)
            pinned.write_text("fake", encoding="utf-8")
            pinned.chmod(0o755)
            commands = {"typst": "/opt/typst", "kpsewhich": "/usr/bin/kpsewhich"}

            for on_path, expected in (
                ("0.16.0", "Typst: 0.16.0 at /opt/typst"),
                ("0.14.2", f"Typst: 0.15.1 at {pinned}"),
            ):
                with self.subTest(on_path):
                    output = self._report(commands, {"/opt/typst": on_path, str(pinned): "0.15.1"}, home)
                    self.assertIn(expected, output)
                    self.assertIn("pse-visualize:flowsheet, pse-visualize:touying): ready", output)

            self.assertIn(f"Typst: 0.15.1 at {pinned}", self._report({}, {str(pinned): "0.15.1"}, home))
            pinned.unlink()
            self.assertIn(
                "pse-visualize:flowsheet, pse-visualize:touying): missing typst",
                self._report(commands, {"/opt/typst": "0.14.2"}, home),
            )
            self.assertIn(
                "Typst: 0.14.2 on PATH is older than 0.15",
                self._report(commands, {"/opt/typst": "0.14.2"}, home),
            )
            self.assertIn("Typst: not found", self._report({"typst": None}, {}, home))

    def test_any_tex_engine_makes_plain_latex_ready(self) -> None:
        cases = (
            (("pdflatex", "bibtex"), "ready", "missing lualatex, biber"),
            (("tectonic",), "ready", "missing lualatex, biber"),
            (("lualatex", "biber", "latexmk"), "ready", "ready"),
            (("bibtex", "latexmk"), "unavailable", "missing lualatex, biber"),
        )
        with tempfile.TemporaryDirectory() as tmp:
            for tools, state, house in cases:
                with self.subTest(tools=tools):
                    output = self._report({tool: f"/usr/bin/{tool}" for tool in tools}, {}, Path(tmp))
                    self.assertIn(f"Documents (Plain LaTeX) — {state}", output)
                    self.assertIn(f"PSE house templates): {house}", output)
                    self.assertIn("Beamer / ChemE packages (beamer.cls, mhchem.sty): not checked", output)

    def test_house_toolchain_check_detects_mixed_distributions_without_any_shell(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            texmf, system, tinytex = home / "texlive", home / "bin", home / ".TinyTeX/bin"
            for folder in (texmf, system, tinytex):
                folder.mkdir(parents=True)
            names = ("quarto", "typst", *check_readiness.HOUSE_COMMANDS, *check_readiness.TEX_ENGINES)
            commands = {name: str(system / name) for name in names}
            calls = []

            def run(arguments, **_):
                calls.append([str(argument) for argument in arguments])
                stdout = str(texmf) if "-var-value=TEXMFROOT" in arguments else "/fake/file"
                return check_readiness.subprocess.CompletedProcess(arguments, 0, stdout=stdout, stderr="")

            with (
                patch.object(check_readiness.Path, "home", return_value=home),
                patch.object(check_readiness.shutil, "which", side_effect=commands.get),
                patch.object(check_readiness.subprocess, "run", side_effect=run),
                patch.object(check_readiness, "python_module_available", return_value=True),
                patch.object(check_readiness, "backend_problems", return_value=[]),
            ):
                self.assertIn(f"toolchain check: ready (TeX Live ({texmf}))", check_readiness.report())
                commands["lualatex"] = str(tinytex / "lualatex")
                self.assertIn("lualatex resolves inside TinyTeX", check_readiness.report())

            self.assertTrue(calls)
            for call in calls:
                self.assertNotIn("bash", Path(call[0]).name)
                self.assertFalse(any(argument.endswith(".sh") for argument in call), call)

    def test_build_helper_resolves_typst_without_network(self) -> None:
        builder = check_readiness.typst_build
        help_run = subprocess.run(
            [sys.executable, builder.__file__, "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(0, help_run.returncode, help_run.stderr)
        self.assertIn("--download", help_run.stdout)

        with tempfile.TemporaryDirectory() as tmp:
            figure = Path(tmp) / "figure.typ"
            figure.write_text("", encoding="utf-8")
            for flags, downloads in (([], 0), (["--download"], 1)):
                with (
                    self.subTest(flags=flags),
                    patch.dict(builder.os.environ, {"PSE_USE_PINNED_TYPST": ""}),
                    patch.object(builder.Path, "home", return_value=Path(tmp)),
                    patch.object(builder.shutil, "which", return_value=None),
                    patch.object(builder.urllib.request, "urlopen", side_effect=OSError("offline")) as urlopen,
                    patch("sys.stderr", new_callable=io.StringIO) as stderr,
                ):
                    self.assertEqual(1, builder.main([str(figure), "--font-path", tmp, *flags]))
                    self.assertEqual(downloads, urlopen.call_count)
                    self.assertIn("download failed" if downloads else "rerun with --download", stderr.getvalue())

            with (
                patch.object(builder.Path, "home", return_value=Path(tmp)),
                patch.object(builder.platform, "machine", return_value="x86_64"),
                patch.object(builder.urllib.request, "urlopen", return_value=io.BytesIO(b"tampered")),
            ):
                with self.assertRaisesRegex(RuntimeError, "SHA-256 mismatch"):
                    builder.download_pinned()
                self.assertFalse(builder.pinned_path().exists())

        shell = Path(builder.__file__).with_name("build.sh").read_text(encoding="utf-8")
        for (system, _), (target, digest) in builder.RELEASES.items():
            if system != "win32":
                self.assertRegex(shell, rf"target={target}\s+digest={digest}")


if __name__ == "__main__":
    unittest.main()
