from __future__ import annotations

import importlib.util
import json
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "plugin/scripts/visualize/submission_preflight.py"


class SubmissionPreflightTests(unittest.TestCase):
    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            text=True,
            capture_output=True,
            check=False,
        )

    def test_clean_submission_passes_including_double_blind(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "submission"
            (bundle / "figures").mkdir(parents=True)
            (bundle / "sections").mkdir()
            (bundle / "figures/fig1.pdf").write_bytes(b"%PDF-1.4\n")
            (bundle / "sections/methods.tex").write_text("Model equations follow.\n", encoding="utf-8")
            (bundle / "main.bbl").write_text("\\begin{thebibliography}{1}\\end{thebibliography}\n", encoding="utf-8")
            (bundle / "main.tex").write_text(
                "\\documentclass{article}\n"
                "\\author{Anonymous Authors}\n"
                "\\begin{document}\n"
                "\\input{sections/methods}\n"
                "\\includegraphics{figures/fig1}\n"
                "\\bibliography{references}\n"
                "\\end{document}\n",
                encoding="utf-8",
            )
            res = self.run_cli(str(bundle), "--double-blind", "--json")
            self.assertEqual(0, res.returncode, res.stdout + res.stderr)
            report = json.loads(res.stdout)
            self.assertEqual("pass", report["status"])
            self.assertEqual(0, report["counts"]["total"])

    def test_catches_missing_bbl_paths_stray_files_markers_and_bundle_size(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "bad_submission"
            (bundle / "figures").mkdir(parents=True)
            (bundle / "figures/PlotOne.pdf").write_bytes(b"%PDF-1.4\n" + b"0" * (2 * 1024 * 1024))
            (bundle / "rebuttal_v2.tex").write_text("Referee response notes.\n", encoding="utf-8")
            (bundle / "main.aux").write_text("\\relax\n", encoding="utf-8")
            main_tex = bundle / "main.tex"
            main_tex.write_text(
                "\\documentclass{article}\n"
                "\\begin{document}\n"
                "% TO" + "DO: check pressure units before upload\n"
                "\\input{/abs/path/section.tex}\n"
                "\\includegraphics{figures/plotone.pdf}\n"
                "\\includegraphics{figures/does_not_exist.pdf}\n"
                "\\bibliography{references}\n"
                "\\end{document}\n",
                encoding="utf-8",
            )
            res = self.run_cli(str(main_tex), "--max-mb", "1.0", "--json")
            self.assertEqual(1, res.returncode, res.stdout + res.stderr)
            report = json.loads(res.stdout)
            codes = {item["code"] for item in report["findings"]}
            self.assertEqual(
                {
                    "private_marker",
                    "absolute_path",
                    "case_mismatch",
                    "missing_include",
                    "missing_bbl",
                    "stray_editorial_file",
                    "stray_aux_file",
                    "bundle_size",
                },
                codes,
            )

    def test_double_blind_detects_author_email_affiliation_ack_and_repo_urls(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "blind"
            bundle.mkdir()
            (bundle / "main.tex").write_text(
                "\\documentclass{article}\\providecommand{\\affiliation}[1]{}\n"
                "\\author{Alice Smith}\n"
                "\\affiliation{Department of Chemical Engineering}\n"
                "\\begin{document}\n"
                "Contact alice@example.edu or see https://github.com/alice/pse-model.\n"
                "\\section*{Acknowledgments}\n"
                "Supported by grant 12345.\n"
                "\\end{document}\n",
                encoding="utf-8",
            )
            # Without --double-blind, none of these are flagged
            open_res = self.run_cli(str(bundle), "--json")
            self.assertEqual(0, open_res.returncode, open_res.stdout + open_res.stderr)
            self.assertEqual(0, json.loads(open_res.stdout)["counts"]["total"])

            # With --double-blind, all 5 leaks are caught
            blind_res = self.run_cli(str(bundle), "--double-blind", "--json")
            self.assertEqual(1, blind_res.returncode, blind_res.stdout + blind_res.stderr)
            findings = json.loads(blind_res.stdout)["findings"]
            self.assertTrue(all(item["code"] == "double_blind_leak" for item in findings))
            self.assertEqual(5, len(findings), findings)

    def test_double_blind_detects_nested_braces_and_multiline_blocks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "blind_nested"
            bundle.mkdir()
            (bundle / "main.tex").write_text(
                "\\documentclass{article}\\providecommand{\\affiliation}[1]{}\n"
                "\\author{Tanner Polley$^{1}$ and Joachim Gro{\\ss}$^{2}$}\n"
                "\\affiliation{\n"
                "  % comment inside affiliation\n"
                "  Department of Chemical Engineering,\n"
                "  University of Example\n"
                "}\n"
                "\\thanks{\n"
                "  Supported by \\textbf{NSF}\n"
                "}\n"
                "% \\author{Commented Out Author}\n"
                "\\begin{document}\n"
                "Body text.\n"
                "\\end{document}\n",
                encoding="utf-8",
            )
            res = self.run_cli(str(bundle), "--double-blind", "--json")
            self.assertEqual(1, res.returncode, res.stdout + res.stderr)
            findings = json.loads(res.stdout)["findings"]
            self.assertEqual(3, len(findings), findings)
            self.assertTrue(all(item["code"] == "double_blind_leak" for item in findings))
            lines = {item["line"] for item in findings}
            self.assertEqual({2, 3, 8}, lines)
            messages = "\n".join(item["message"] for item in findings)
            self.assertIn("Tanner Polley", messages)
            self.assertIn("Joachim Gro{\\ss}", messages)
            self.assertIn("Department of Chemical Engineering", messages)
            self.assertIn("NSF", messages)
            self.assertNotIn("Commented Out Author", messages)

    def test_active_diff_figures_and_dotted_graphic_stems_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "active_figs"
            (bundle / "figures").mkdir(parents=True)
            (bundle / "figures/finite_diff.pdf").write_bytes(b"%PDF-1.4\n")
            (bundle / "temp_diff.pdf").write_bytes(b"%PDF-1.4\n")
            (bundle / "figures/x_0.5_profile.pdf").write_bytes(b"%PDF-1.4\n")
            (bundle / "main.tex").write_text(
                "\\documentclass{article}\n"
                "\\begin{document}\n"
                "\\includegraphics{figures/finite_diff.pdf}\n"
                "\\includegraphics{temp_diff}\n"
                "\\includegraphics{figures/x_0.5_profile}\n"
                "\\end{document}\n",
                encoding="utf-8",
            )
            res = self.run_cli(str(bundle), "--json")
            self.assertEqual(0, res.returncode, res.stdout + res.stderr)
            report = json.loads(res.stdout)
            self.assertEqual("pass", report["status"], report)
            self.assertEqual(0, report["counts"]["total"], report)

            # An unreferenced *diff* file is still flagged as stray_editorial_file
            (bundle / "manuscript_diff.pdf").write_bytes(b"%PDF-1.4\n")
            res_stray = self.run_cli(str(bundle), "--json")
            self.assertEqual(1, res_stray.returncode, res_stray.stdout + res_stray.stderr)
            stray_findings = json.loads(res_stray.stdout)["findings"]
            self.assertEqual(1, len(stray_findings), stray_findings)
            self.assertEqual("stray_editorial_file", stray_findings[0]["code"])
            self.assertEqual("manuscript_diff.pdf", stray_findings[0]["path"])

    def test_undefined_custom_macros_fail_fast_without_flagging_standard_or_defined_ones(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "macros"
            bundle.mkdir()
            (bundle / "main.tex").write_text(
                "\\documentclass{article}\n"
                "\\usepackage{amsmath,amssymb,siunitx,booktabs,graphicx,hyperref,tikz}\n"
                "\\newcommand{\\dd}{\\mathrm{d}}\n"
                "\\DeclareMathOperator{\\Tr}{Tr}\n"
                "\\providecommand{\\abs}[1]{\\left|#1\\right|}\n"
                "\\def\\half{\\tfrac{1}{2}}\n"
                "\\NewDocumentCommand{\\vect}{m}{\\mathbf{#1}}\n"
                "\\begin{document}\n"
                "\\section{Model}\\label{sec:model}\n"
                "At \\SI{298.15}{\\kelvin} and \\qty{1}{\\bar}, $\\frac{\\dd x}{\\dd t} = \\half \\Tr A + \\abs{\\vect{b}}$.\n"
                "\\begin{tabular}{ll}\\toprule a & b \\\\ \\midrule \\bottomrule\\end{tabular}\n"
                "\\begin{tikzpicture}\\draw (0,0) -- (1,1); \\node at (0,0) {x};\\end{tikzpicture}\n"
                "See \\href{https://example.org}{the data}. % \\commentedout is not used\n"
                "$\\ev{H}$ and $\\rv{x}$, again $\\ev{H}$.\n"
                "\\end{document}\n",
                encoding="utf-8",
            )
            res = self.run_cli(str(bundle), "--json")
            # Fail fast only when every loaded class and package is inspectable in the TeX tree; otherwise advise.
            loaded = ("article.cls", "amsmath.sty", "amssymb.sty", "siunitx.sty", "booktabs.sty", "graphicx.sty",
                      "hyperref.sty", "tikz.sty")
            kpse = shutil.which("kpsewhich")
            all_inspectable = bool(kpse) and all(
                subprocess.run([kpse, name], capture_output=True, text=True, check=False).stdout.strip()
                for name in loaded
            )
            severity = "error" if all_inspectable else "warning"
            self.assertEqual(int(severity == "error"), res.returncode, res.stdout + res.stderr)
            findings = [item for item in json.loads(res.stdout)["findings"] if item["code"] == "undefined_macro"]
            self.assertEqual({("\\ev", 14, severity), ("\\rv", 14, severity)},
                             {(item["message"].split()[0], item["line"], item["severity"]) for item in findings})

            # A preamble fragment has no document class, so its packages are unknown and nothing is judged.
            (bundle / "main.tex").write_text("\\setbeamersize{text margin left=1cm}\n\\rv\n", encoding="utf-8")
            self.assertEqual([], [item for item in json.loads(self.run_cli(str(bundle), "--json").stdout)["findings"]
                                  if item["code"] == "undefined_macro"])

    def test_undefined_macro_check_reads_loaded_packages_and_downgrades_unread_ones(self) -> None:
        spec = importlib.util.spec_from_file_location("submission_preflight", SCRIPT)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module  # dataclasses resolve their module while the class is built
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as tmp:
            bundle, texmf = Path(tmp) / "paper", Path(tmp) / "texmf"
            bundle.mkdir()
            texmf.mkdir()
            (texmf / "revtex4-2.cls").write_text("\\newcommand\\affiliation[1]{}\n\\RequirePackage{physics}\n")
            (texmf / "physics.sty").write_text("\\DeclareDocumentCommand\\ev{m}{\\langle #1\\rangle}\n")
            main = bundle / "main.tex"
            main.write_text("\\documentclass{revtex4-2}\n\\affiliation{X}\n\\begin{document}\n$\\ev{H}$ \\rv{x}\n\\end{document}\n")

            def finder(available):
                return lambda names: {name: texmf / name for name in names if name in available}

            read = module._undefined_macro_findings([main], bundle, finder({"revtex4-2.cls", "physics.sty"}))
            self.assertEqual([("error", 4)], [(item.severity, item.line) for item in read])
            self.assertTrue(read[0].message.startswith("\\rv "))
            (texmf / "latex.ltx").write_text("\\def\\documentclass{}\n")
            unread = module._undefined_macro_findings([main], bundle, finder({"latex.ltx"}))
            self.assertEqual({"\\affiliation", "\\ev", "\\rv"}, {item.message.split()[0] for item in unread})
            self.assertTrue(all(item.severity == "warning" and "not inspected: revtex4-2.cls" in item.message
                                for item in unread))
            no_tex = module._undefined_macro_findings([main], bundle, finder(set()))
            self.assertTrue(no_tex and all(item.severity == "warning" and "no TeX installation was read" in item.message
                                           for item in no_tex))

    def test_line_breaks_and_custom_declare_definers_do_not_false_positive(self) -> None:
        spec = importlib.util.spec_from_file_location("submission_preflight", SCRIPT)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle = root / "bundle"
            texmf = root / "texmf"
            bundle.mkdir()
            texmf.mkdir()
            (texmf / "article.cls").write_text("\\def\\documentclass{}\n\\def\\title{}\n\\def\\makecell{}\n")
            (texmf / "derivative.sty").write_text("\\DeclareDerivative{\\pdv}{\\partial}\n")
            main = bundle / "main.tex"
            main.write_text(
                "\\documentclass{article}\n"
                "\\usepackage{derivative}\n"
                "\\title{Short\\\\Subtitle}\n"
                "\\begin{document}\n"
                "\\makecell{Source\\\\range} and $\\pdv{f}{x}$ and \\\\\\rv\n"
                "\\end{document}\n",
                encoding="utf-8",
            )
            finder = lambda names: {name: texmf / name for name in names if (texmf / name).is_file()}
            findings = module._undefined_macro_findings([main], bundle, finder)
            self.assertEqual([("error", "\\rv", 5)], [(f.severity, f.message.split()[0], f.line) for f in findings])

    def test_bibliography_freshness_reads_a_legacy_records_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "project"
            latex = project / "docs/scientific/latex"
            latex.mkdir(parents=True)
            (latex / "main.tex").write_text("Body.\n", encoding="utf-8")
            (latex / "references.bib").write_text("@article{a, title={Old}}\n", encoding="utf-8")
            (project / "export.bib").write_text("@article{a, title={New}}\n", encoding="utf-8")
            (project / "docs/scientific/CONTEXT.md").write_text("bibliography export: export.bib\n", encoding="utf-8")
            res = self.run_cli(str(latex), "--json")
            findings = json.loads(res.stdout)["findings"]
            self.assertEqual(1, res.returncode)
            self.assertEqual([("error", "bibliography_stale")], [(f["severity"], f["code"]) for f in findings])
            self.assertIn("docs/scientific/latex/references.bib", " ".join(f["path"] or "" for f in findings))

    def test_bibliography_freshness_against_configured_export(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "project"
            latex = project / "docs/pse/latex"
            latex.mkdir(parents=True)
            (latex / "main.tex").write_text("Body.\n", encoding="utf-8")
            snapshot = latex / "references.bib"
            snapshot.write_text("@article{a, title={Old}}\n", encoding="utf-8")
            export = project / "export.bib"
            export.write_bytes(snapshot.read_bytes())
            context = project / "docs/pse/CONTEXT.md"
            template = (
                "# Scientific context\n\nrepository role: analysis\n\n"
                "## Scientific map\n\n"
                "- Better BibTeX export, if copied: add a standalone `bibliography export:`\n"
                "  line with the `.bib` path\n"
            )

            def check(*args: str) -> tuple[int, list[tuple[str, str]], str]:
                res = self.run_cli(str(latex), "--json", *args)
                findings = json.loads(res.stdout)["findings"]
                return (res.returncode, [(item["severity"], item["code"]) for item in findings],
                        " ".join(item["message"] for item in findings))

            # The unfilled Setup template configures nothing, even with a differing export on disk.
            context.write_text(template, encoding="utf-8")
            export.write_text("@article{a, title={New}}\n", encoding="utf-8")
            self.assertEqual((0, []), check()[:2])

            stale = [("error", "bibliography_stale")]
            code, found, message = check("--bib-source", str(export))
            self.assertEqual((1, stale), (code, found))
            self.assertIn("sync_bibliography.py", message)
            self.assertIn(str(snapshot.resolve()), message)

            context.write_text(template + "\nbibliography export: export.bib\n", encoding="utf-8")
            self.assertEqual((1, stale), check()[:2])

            for wrapped in ("`bibliography export: export.bib`", "- `bibliography export: export.bib`"):
                context.write_text(template + f"\n{wrapped}\n", encoding="utf-8")
                self.assertEqual((1, stale), check()[:2], wrapped)

            export.write_bytes(snapshot.read_bytes())
            self.assertEqual((0, []), check()[:2])
            self.assertEqual((0, []), check("--bib-source", str(export))[:2])

            # A distinct stale references.bib copied into a submission folder inside the project is also flagged.
            submission = project / "submission"
            submission.mkdir()
            (submission / "main.tex").write_text("Body.\n", encoding="utf-8")
            (submission / "references.bib").write_text("@article{a, title={StaleCopy}}\n", encoding="utf-8")
            sub_res = self.run_cli(str(submission), "--json")
            sub_findings = json.loads(sub_res.stdout)["findings"]
            self.assertEqual(1, sub_res.returncode)
            self.assertEqual(
                [("error", "bibliography_stale", "references.bib")],
                [(f["severity"], f["code"], f["path"]) for f in sub_findings],
            )

            context.write_text(template + "\n- Bibliography export: `gone.bib`\n", encoding="utf-8")
            code, found, message = check()
            self.assertEqual((0, [("warning", "bibliography_export_unusable")]), (code, found))
            self.assertIn("Better BibTeX export does not exist", message)
            self.assertIn("gone.bib", message)

            context.write_text(template + "\nbibliography export: ~nosuchuser_zz/export.bib\n", encoding="utf-8")
            code, found, _ = check()
            self.assertEqual((0, [("warning", "bibliography_export_unusable")]), (code, found))

    def test_missing_target_returns_exit_code_2(self) -> None:
        res = self.run_cli("/nonexistent/submission/dir")
        self.assertEqual(2, res.returncode)
        self.assertIn("does not exist", res.stderr)


if __name__ == "__main__":
    unittest.main()
