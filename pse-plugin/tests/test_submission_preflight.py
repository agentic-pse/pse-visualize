from __future__ import annotations

import json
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
                "\\documentclass{article}\n"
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

    def test_missing_target_returns_exit_code_2(self) -> None:
        res = self.run_cli("/nonexistent/submission/dir")
        self.assertEqual(2, res.returncode)
        self.assertIn("does not exist", res.stderr)


if __name__ == "__main__":
    unittest.main()
