from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class VisualizeScriptTests(unittest.TestCase):
    def run_script(
        self,
        relative_path: str,
        *args: str,
        cwd: Path | None = None,
        env: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        script = ROOT / relative_path
        runner = ["bash", str(script)] if script.suffix == ".sh" else [sys.executable, str(script)]
        return subprocess.run(
            [*runner, *args],
            cwd=cwd or ROOT,
            env=env or os.environ.copy(),
            text=True,
            capture_output=True,
            check=False,
        )

    def test_sync_entrypoint_is_executable(self) -> None:
        self.assertTrue(os.access(ROOT / "scripts/sync-live.sh", os.X_OK))

    def test_check_latex_toolchain_accepts_system_texlive_and_tinytex(self) -> None:
        checker = ROOT / "plugin/scripts/visualize/check-latex-toolchain.sh"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fake_home = root / "home"
            tinytex = fake_home / ".TinyTeX"
            tinytex_bin = tinytex / "bin"
            system_texmf = root / "usr/share/texlive"
            system_bin = root / "usr/bin"
            for folder in (tinytex_bin, system_texmf, system_bin):
                folder.mkdir(parents=True)

            def make_bin(folder: Path, texmf_root: Path) -> None:
                (folder / "quarto").write_text("#!/usr/bin/env bash\necho 1.6.0\n", encoding="utf-8")
                (folder / "kpsewhich").write_text(
                    "#!/usr/bin/env bash\n"
                    f'if [[ "${{1:-}}" == "-var-value=TEXMFROOT" ]]; then echo "{texmf_root}"; exit 0; fi\n'
                    'echo "/fake/$1"\n',
                    encoding="utf-8",
                )
                (folder / "lualatex").write_text(
                    "#!/usr/bin/env bash\necho 'This is LuaHBTeX, Version 1.18.0'\n",
                    encoding="utf-8",
                )
                for tool in ("latexmk", "biber", "dvilualatex", "dvisvgm"):
                    (folder / tool).write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
                for tool in ("quarto", "kpsewhich", "lualatex", "latexmk", "biber", "dvilualatex", "dvisvgm"):
                    (folder / tool).chmod(0o755)

            make_bin(system_bin, system_texmf)
            make_bin(tinytex_bin, tinytex)

            with self.subTest(distribution="system TeX Live"):
                env = {**os.environ, "HOME": str(fake_home), "PATH": f"{system_bin}:/usr/bin:/bin"}
                result = subprocess.run(["bash", str(checker)], env=env, text=True, capture_output=True, check=False)
                self.assertEqual(0, result.returncode, result.stdout + result.stderr)
                self.assertIn("PSE LaTeX toolchain ready", result.stdout)
                self.assertIn(f"distribution: TeX Live ({system_texmf})", result.stdout)

            with self.subTest(distribution="TinyTeX"):
                env = {**os.environ, "HOME": str(fake_home), "PATH": f"{tinytex_bin}:/usr/bin:/bin"}
                result = subprocess.run(["bash", str(checker)], env=env, text=True, capture_output=True, check=False)
                self.assertEqual(0, result.returncode, result.stdout + result.stderr)
                self.assertIn("PSE LaTeX toolchain ready", result.stdout)
                self.assertIn(f"distribution: TinyTeX ({tinytex})", result.stdout)

            with self.subTest(distribution="mixed TeX Live and TinyTeX"):
                mixed_bin = root / "mixed-bin"
                mixed_bin.mkdir()
                make_bin(mixed_bin, system_texmf)
                (mixed_bin / "lualatex").unlink()
                (mixed_bin / "lualatex").symlink_to(tinytex_bin / "lualatex")
                env = {**os.environ, "HOME": str(fake_home), "PATH": f"{mixed_bin}:/usr/bin:/bin"}
                result = subprocess.run(["bash", str(checker)], env=env, text=True, capture_output=True, check=False)
                self.assertNotEqual(0, result.returncode)
                self.assertIn("resolves inside TinyTeX", result.stderr)

    def test_quarto_render_defaults_to_html_and_preserves_selected_formats(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            quarto = root / "quarto"
            quarto.write_text(f"#!{sys.executable}\nimport json, sys\nprint(json.dumps(sys.argv[1:]))\n", encoding="utf-8")
            quarto.chmod(0o755)
            environment = {**os.environ, "PATH": str(root) + os.pathsep + os.environ["PATH"]}
            for arguments in ((), ("--to", "pdf"), ("--to=pdf",), ("-t", "pdf")):
                result = self.run_script(
                    "plugin/assets/visualize/project/quarto/render.sh",
                    *arguments,
                    env=environment,
                    cwd=root,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                expected = list(arguments) if arguments else ["--to", "html"]
                self.assertEqual(
                    json.loads(result.stdout),
                    ["render", *expected, "-M", "latex-auto-install:false", "--no-execute"],
                )

    def test_quarto_render_finds_its_managed_root_from_another_directory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project = root / "analyses"
            project.mkdir()
            wrapper = project / "render.sh"
            shutil.copyfile(ROOT / "plugin/assets/visualize/project/quarto/render.sh", wrapper)
            (project / "_pse-manuscript.json").write_text("{}\n", encoding="utf-8")
            (project / "_quarto.yml").write_text("project:\n  type: website\n", encoding="utf-8")
            quarto = root / "quarto"
            quarto.write_text(f"#!{sys.executable}\nimport os\nprint(os.getcwd())\n", encoding="utf-8")
            quarto.chmod(0o755)
            result = subprocess.run(
                ["bash", str(wrapper)],
                cwd=root,
                capture_output=True,
                text=True,
                env={**os.environ, "PATH": str(root) + os.pathsep + os.environ["PATH"]},
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), str(project))

    def test_quarto_render_refuses_managed_project_hooks(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "_pse-manuscript.json").touch()
            for config in ('{"project": {"pre-render": "prepare.sh"}}', "project:\n  post-render: cleanup.sh\n"):
                (root / "_quarto.yml").write_text(config, encoding="utf-8")
                result = self.run_script("plugin/assets/visualize/project/quarto/render.sh", cwd=root)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn("without pre-render and post-render hooks", result.stderr)

    def test_visual_qa_rejects_type3_fonts(self) -> None:
        for tool in ("pdflatex", "kpsewhich"):
            if not shutil.which(tool):
                self.skipTest(f"{tool} is unavailable")
        if subprocess.run(["kpsewhich", "lmodern.sty"], capture_output=True).returncode:
            self.skipTest("Latin Modern TeX package is unavailable")
        sys.path.insert(0, str(ROOT / "plugin/scripts/visualize"))
        from latex_visual_qa import backend_problems  # noqa: E402

        if problems := backend_problems():
            self.skipTest("; ".join(problems))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, preamble in (("bitmap", r"\pdfmapfile{}"), ("vector", r"\usepackage{lmodern}")):
                (root / f"{name}.tex").write_text(
                    r"\documentclass{article}" + preamble + r"\begin{document}Font check.\end{document}",
                    encoding="utf-8",
                )
                build = subprocess.run(
                    ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", f"{name}.tex"],
                    cwd=root,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(build.returncode, 0, build.stdout)
                result = self.run_script(
                    "plugin/scripts/visualize/latex_visual_qa.py",
                    str(root / f"{name}.pdf"),
                    "--profile",
                    "article",
                    "--output-dir",
                    str(root / name),
                    cwd=root,
                )
                if name == "bitmap":
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertIn("Type 3 fonts found", result.stderr)
                else:
                    self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
