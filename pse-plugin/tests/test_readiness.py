from __future__ import annotations

import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from plugin.scripts.workflow import check_readiness


class ReadinessTests(unittest.TestCase):
    def _mock_doctor_payload(self) -> dict:
        return {
            "ok": False,
            "identity": {"package": {"name": "pse-zotero"}},
            "readiness": {
                "zotero_local_api": {"ready": False},
                "retained_corpus": {"ready": True},
                "mathpix": {"ready": False, "reason": "explicit library consent is not granted"},
            },
        }

    def test_plain_latex_and_quarto_not_downgraded_by_missing_snakemake(self) -> None:
        commands = {
            "git": "/usr/bin/git",
            "lualatex": "/usr/bin/lualatex",
            "latexmk": "/usr/bin/latexmk",
            "quarto": "/usr/local/bin/quarto",
            "kpsewhich": "/usr/bin/kpsewhich",
            "snakemake": None,
            "typst": "/usr/local/bin/typst",
            "pdffonts": "/usr/bin/pdffonts",
            "pdftotext": "/usr/bin/pdftotext",
            "pdftoppm": "/usr/bin/pdftoppm",
            "mutool": "/usr/bin/mutool",
            "pse-zotero": "/usr/local/bin/pse-zotero",
        }
        doctor = self._mock_doctor_payload()
        with (
            patch.object(check_readiness.shutil, "which", side_effect=commands.get),
            patch.object(check_readiness, "latex_check", return_value="ready (TeX Live /usr/share/texlive)"),
            patch.object(check_readiness, "kpsewhich_present", return_value=True),
            patch.object(check_readiness.typst_build, "find_typst", return_value=("/usr/local/bin/typst", "0.15.1")),
            patch.object(check_readiness, "python_module_available", return_value=True),
            patch.object(
                check_readiness.subprocess,
                "run",
                return_value=check_readiness.subprocess.CompletedProcess(
                    ["pse-zotero", "doctor", "--json"], 1, stdout=json.dumps(doctor), stderr=""
                ),
            ),
        ):
            output = check_readiness.report()

        self.assertIn("Documents (Plain LaTeX) — ready", output)
        self.assertIn("Documents (Quarto / Beamer / ChemE) — ready", output)
        self.assertIn("Visuals & QA — ready", output)
        self.assertIn("Workflow automation (optional) — unavailable", output)
        self.assertIn("Snakemake: missing; optional workflow automation", output)

    def test_plain_latex_stays_ready_when_quarto_is_absent(self) -> None:
        commands = {
            "git": "/usr/bin/git",
            "lualatex": "/usr/bin/lualatex",
            "latexmk": "/usr/bin/latexmk",
            "quarto": None,
            "kpsewhich": "/usr/bin/kpsewhich",
            "snakemake": None,
            "typst": "/usr/local/bin/typst",
            "pdffonts": "/usr/bin/pdffonts",
            "pdftotext": "/usr/bin/pdftotext",
            "pdftoppm": "/usr/bin/pdftoppm",
            "mutool": "/usr/bin/mutool",
            "pse-zotero": None,
        }
        with (
            patch.object(check_readiness.shutil, "which", side_effect=commands.get),
            patch.object(check_readiness, "latex_check", return_value="missing command: quarto"),
            patch.object(check_readiness, "kpsewhich_present", return_value=True),
            patch.object(check_readiness, "python_module_available", return_value=True),
        ):
            output = check_readiness.report()

        self.assertIn("Documents (Plain LaTeX) — ready", output)
        self.assertIn("Documents (Quarto / Beamer / ChemE) — partial", output)
        self.assertIn("Quarto: missing", output)

    def test_reports_shipped_skill_runtime_dependencies_and_missing_classes(self) -> None:
        commands = {
            "git": "/usr/bin/git",
            "lualatex": "/usr/bin/lualatex",
            "latexmk": "/usr/bin/latexmk",
            "quarto": "/usr/local/bin/quarto",
            "kpsewhich": "/usr/bin/kpsewhich",
            "snakemake": "/usr/local/bin/snakemake",
            "typst": "/usr/local/bin/typst",
            "pdffonts": "/usr/bin/pdffonts",
            "pdftotext": "/usr/bin/pdftotext",
            "pdftoppm": None,
            "mutool": None,
            "pse-zotero": "/usr/local/bin/pse-zotero",
        }
        present_tex = {
            "beamer.cls": False,
            "mhchem.sty": True,
            "lmroman10-regular.otf": True,
            "latinmodern-math.otf": False,
        }
        present_mods = {"matplotlib": True, "cv2": False}
        doctor = self._mock_doctor_payload()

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
                check_readiness.subprocess,
                "run",
                return_value=check_readiness.subprocess.CompletedProcess(
                    ["pse-zotero", "doctor", "--json"], 1, stdout=json.dumps(doctor), stderr=""
                ),
            ),
        ):
            output = check_readiness.report()

        self.assertIn("Documents (Plain LaTeX) — ready", output)
        self.assertIn("Documents (Quarto / Beamer / ChemE) — partial", output)
        self.assertIn("Beamer / ChemE packages (beamer.cls, mhchem.sty): missing beamer.cls", output)
        self.assertIn("LaTeX toolchain check: missing TeX file: beamer.cls", output)
        self.assertIn("Visuals & QA — partial", output)
        self.assertIn("matplotlib (pse:plot): present", output)
        self.assertIn("cv2 / OpenCV (pse:digitize): missing", output)
        self.assertIn("PDF visual QA (pdffonts, pdftotext, pdftoppm, mutool; latex_visual_qa.py): missing pdftoppm, mutool", output)
        self.assertIn("Flowsheet Typst & Latin Modern OTF (typst, lmroman10-regular.otf, latinmodern-math.otf; pse:flowsheet): missing latinmodern-math.otf", output)
        self.assertIn("Workflow automation (optional) — ready", output)
        self.assertIn("Sources — partial", output)
        self.assertIn("Retained corpus: ready", output)
        self.assertNotIn("Retained data", output)
        self.assertIn("Mathpix: not ready (explicit library consent is not granted)", output)

    def test_broken_or_missing_mutool_is_diagnosed_not_reported_present(self) -> None:
        commands = {name: f"/usr/bin/{name}" for name in (
            "git", "lualatex", "latexmk", "quarto", "kpsewhich", "typst", "pdffonts", "pdftotext", "pdftoppm", "mutool")}
        loader = "mutool: error while loading shared libraries: libgumbo.so.1: cannot open shared object file"

        def run(arguments, **_):
            broken = arguments[0].endswith("mutool")
            return check_readiness.subprocess.CompletedProcess(arguments, 127 if broken else 0, stdout="",
                                                               stderr=loader if broken else "version 24")

        patches = (
            patch.object(check_readiness, "latex_check", return_value="ready (TeX Live)"),
            patch.object(check_readiness, "kpsewhich_present", return_value=True),
            patch.object(check_readiness, "python_module_available", return_value=True),
            patch.object(check_readiness.subprocess, "run", side_effect=run),
            patch.object(check_readiness.typst_build, "find_typst", return_value=("/usr/bin/typst", "0.15.1")),
        )
        for case, which in (("broken", commands.get), ("missing", {**commands, "mutool": None}.get)):
            with self.subTest(case), patch.object(check_readiness.shutil, "which", side_effect=which):
                for item in patches:
                    item.start()
                try:
                    output = check_readiness.report()
                finally:
                    for item in patches:
                        item.stop()
                self.assertIn("Visuals & QA — partial", output)
                line = next(line for line in output.splitlines() if line.strip().startswith("PDF visual QA"))
                if case == "broken":
                    self.assertIn("mutool at /usr/bin/mutool cannot load", line)
                    self.assertIn("libgumbo.so.1", line)
                else:
                    self.assertIn("missing mutool (install MuPDF tools)", line)

    def _report(self, commands: dict, versions: dict[str, str], home: Path) -> str:
        """Report with fake tools; `versions` maps a Typst executable to its --version number."""

        def run(arguments, **_):
            version = versions.get(str(arguments[0]))
            return check_readiness.subprocess.CompletedProcess(
                arguments, 0, stdout=f"typst {version} (test)" if version else "", stderr="")

        with (
            patch.object(check_readiness.Path, "home", return_value=home),
            patch.object(check_readiness.shutil, "which", side_effect=commands.get),
            patch.object(check_readiness.subprocess, "run", side_effect=run),
            patch.object(check_readiness, "tool_problem", return_value=None),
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

            for on_path, expected in (("0.16.0", "Typst: 0.16.0 at /opt/typst"),
                                      ("0.14.2", f"Typst: 0.15.1 at {pinned}")):
                with self.subTest(on_path):
                    output = self._report(commands, {"/opt/typst": on_path, str(pinned): "0.15.1"}, home)
                    self.assertIn(expected, output)
                    self.assertIn("pse:flowsheet): ready", output)

            self.assertIn(f"Typst: 0.15.1 at {pinned}", self._report({}, {str(pinned): "0.15.1"}, home))
            pinned.unlink()
            self.assertIn("pse:flowsheet): missing typst", self._report(commands, {"/opt/typst": "0.14.2"}, home))
            self.assertIn("Typst: 0.14.2 on PATH is older than 0.15",
                          self._report(commands, {"/opt/typst": "0.14.2"}, home))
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
            names = ("quarto", "pse-zotero", "typst", *check_readiness.HOUSE_COMMANDS,
                     *check_readiness.TEX_ENGINES, *check_readiness.VISUAL_QA_TOOLS)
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
            ):
                self.assertIn(f"toolchain check: ready (TeX Live ({texmf}))", check_readiness.report())
                commands["lualatex"] = str(tinytex / "lualatex")
                self.assertIn("lualatex resolves inside TinyTeX", check_readiness.report())

            self.assertTrue(calls)
            for call in calls:
                self.assertNotIn("bash", Path(call[0]).name)
                self.assertFalse(any(argument.endswith(".sh") for argument in call), call)

    def test_windows_reports_hooks_unavailable_and_exits_zero(self) -> None:
        with (
            patch.object(check_readiness.sys, "platform", "win32"),
            patch.object(check_readiness.shutil, "which", return_value=None),
            patch.object(check_readiness, "python_module_available", return_value=False),
            patch("sys.stdout", new_callable=io.StringIO) as stdout,
        ):
            self.assertEqual(0, check_readiness.main(["--json"]))
        sections = {item["name"]: item for item in json.loads(stdout.getvalue())["sections"]}
        self.assertEqual("unavailable", sections["Stop hooks (optional)"]["status"])
        self.assertEqual(["POSIX-only; core skills work natively on Windows without hooks"],
                         sections["Stop hooks (optional)"]["details"])

    def test_build_helper_resolves_typst_without_network(self) -> None:
        builder = check_readiness.typst_build
        help_run = subprocess.run([sys.executable, builder.__file__, "--help"],
                                  capture_output=True, text=True, check=False)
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

            # A tampered archive installs nothing.
            with (
                patch.object(builder.Path, "home", return_value=Path(tmp)),
                patch.object(builder.platform, "machine", return_value="x86_64"),
                patch.object(builder.urllib.request, "urlopen", return_value=io.BytesIO(b"tampered")),
            ):
                with self.assertRaisesRegex(RuntimeError, "SHA-256 mismatch"):
                    builder.download_pinned()
                self.assertFalse(builder.pinned_path().exists())

        # Both builders must accept the same digests.
        shell = Path(builder.__file__).with_name("build.sh").read_text(encoding="utf-8")
        for (system, _), (target, digest) in builder.RELEASES.items():
            if system != "win32":
                self.assertRegex(shell, rf"target={target}\s+digest={digest}")


if __name__ == "__main__":
    unittest.main()
