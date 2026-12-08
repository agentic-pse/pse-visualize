from __future__ import annotations

import importlib.util
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]


class RenderingBehaviorTests(unittest.TestCase):
    def test_beamer_starter_wraps_title_and_bookmarks_each_frame(self):
        for tool in ("lualatex", "kpsewhich", "mutool", "pdftotext"):
            if not shutil.which(tool):
                self.skipTest(f"{tool} is unavailable")
        for package in ("beamerthememoloch.sty", "bookmark.sty"):
            if subprocess.run(["kpsewhich", package], capture_output=True).returncode:
                self.skipTest(f"{package} is unavailable")

        title = "How do the experimental measurements and the reference model compare across the full temperature range?"
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            header = ROOT / "plugin/assets/visualize/project/beamer/deck-header.tex"
            shutil.copyfile(header, project / header.name)
            (project / "deck.tex").write_text(rf"""
\documentclass[aspectratio=169]{{beamer}}
\input{{deck-header.tex}}
\begin{{document}}
\begin{{frame}}[t]{{Reference case}}
Body text.
\end{{frame}}
\begin{{frame}}[t]{{{title}}}
Body text.
\only<2>{{Second overlay.}}
\end{{frame}}
\end{{document}}
""", encoding="utf-8")
            build = subprocess.run(
                ["lualatex", "-interaction=nonstopmode", "-halt-on-error", "deck.tex"],
                cwd=project, capture_output=True, text=True,
            )
            self.assertEqual(0, build.returncode, build.stdout + build.stderr)
            self.assertNotIn("Overfull", (project / "deck.log").read_text(encoding="utf-8"))

            outline = subprocess.check_output(["mutool", "show", "deck.pdf", "outline"], cwd=project, text=True)
            self.assertEqual([("Reference case", "1"), (title, "2")], re.findall(r'"([^"]+)"\s+#page=(\d+)', outline))

            extracted = subprocess.check_output(["pdftotext", "-layout", "deck.pdf", "-"], cwd=project, text=True)
            first, second, overlay = [[line.strip() for line in page.splitlines() if line.strip()]
                                      for page in extracted.rstrip("\f").split("\f")]
            self.assertEqual(["Reference case", "Body text.", "1"], first)
            self.assertEqual(title, " ".join(second[:2]))
            self.assertEqual(["Body text.", "2"], second[2:])
            self.assertIn("Second overlay.", " ".join(overlay))
            self.assertEqual("2", overlay[-1])

    def test_flowsheet_gallery_and_examples_build_as_vector_pdfs(self):
        # build.sh downloads this pinned binary when it is absent; the test must not.
        if not (Path.home() / ".local/bin/typst-0.15.1").is_file():
            self.skipTest("typst 0.15.1 is unavailable at ~/.local/bin/typst-0.15.1")
        if not shutil.which("kpsewhich"):
            self.skipTest("kpsewhich is unavailable")
        for font in ("lmroman10-regular.otf", "latinmodern-math.otf"):
            if subprocess.run(["kpsewhich", font], capture_output=True).returncode:
                self.skipTest(f"{font} is unavailable")

        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory) / "process-symbols"
            # Leave the committed PDFs behind so only a fresh build can satisfy the checks.
            shutil.copytree(ROOT / "plugin/assets/visualize/process-symbols", project,
                            ignore=shutil.ignore_patterns("*.pdf", "*.png"))
            sources = [project / "gallery.typ", *sorted((project / "examples").glob("*.typ"))]
            self.assertGreater(len(sources), 1)
            for source in sources:
                with self.subTest(figure=source.name):
                    build = subprocess.run(
                        ["bash", "scripts/build.sh", str(source.relative_to(project))],
                        cwd=project, capture_output=True, text=True,
                    )
                    if "failed to download package" in build.stderr:
                        self.skipTest(f"CeTZ is not cached and cannot be downloaded: {build.stderr}")
                    self.assertEqual(0, build.returncode, build.stdout + build.stderr)
                    self.assertGreater(source.with_suffix(".pdf").stat().st_size, 0)

            for tool in ("pdffonts", "pdfimages"):
                if not shutil.which(tool):
                    self.skipTest(f"figures compiled, but {tool} is unavailable to inspect them")
            for pdf in (source.with_suffix(".pdf") for source in sources if source.with_suffix(".pdf").is_file()):
                with self.subTest(pdf=pdf.name):
                    fonts = subprocess.check_output(["pdffonts", str(pdf)], text=True).splitlines()[2:]
                    self.assertTrue(fonts, "no fonts listed")
                    for font in fonts:
                        self.assertRegex(font, r"\+(LMRoman|LatinModernMath)")
                        self.assertNotIn("Type 3", font)
                        self.assertEqual("yes", font.split()[-5], f"font is not embedded: {font}")
                    images = subprocess.check_output(["pdfimages", "-list", str(pdf)], text=True).splitlines()[2:]
                    self.assertEqual([], images)

    def test_quarto_fixture_renders_article_and_beamer_deck(self):
        for tool in ("quarto", "lualatex", "kpsewhich", "pdfinfo", "pdftotext"):
            if not shutil.which(tool):
                self.skipTest(f"{tool} is unavailable")
        for package in ("scrartcl.cls", "beamerthememoloch.sty", "chemplants.sty", "glossaries-extra.sty", "unicode-math.sty"):
            if subprocess.run(["kpsewhich", package], capture_output=True).returncode:
                self.skipTest(f"{package} is unavailable")

        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory) / "quarto"
            shutil.copytree(ROOT / "tests/fixtures/quarto-chemical-engineering", project,
                            ignore=shutil.ignore_patterns("builds", ".quarto"))
            render = ROOT / "plugin/assets/visualize/project/quarto/render.sh"
            # Width/height ratios: A4 portrait article and 16:9 deck.
            for source, target, title, ratio in (
                ("article.qmd", "pdf", "Quarto + LaTeX: a chemical-engineering bundle in action", 595.276 / 841.89),
                ("deck.qmd", "beamer", "The chemical engineer’s Quarto + LaTeX toolkit", 16 / 9),
            ):
                with self.subTest(document=source):
                    build = subprocess.run(["bash", str(render), source, "--to", target],
                                           cwd=project, capture_output=True, text=True)
                    self.assertEqual(0, build.returncode, build.stdout[-4000:] + build.stderr[-4000:])
                    # Quarto reports unresolved citations and cross-references only as warnings.
                    self.assertNotRegex(build.stdout + build.stderr, r"(?i)\bwarn")
                    pdf = project / "builds" / Path(source).with_suffix(".pdf")
                    width, height = re.search(r"Page size:\s+([\d.]+) x ([\d.]+)",
                                              subprocess.check_output(["pdfinfo", str(pdf)], text=True)).groups()
                    self.assertAlmostEqual(ratio, float(width) / float(height), places=3)
                    text = subprocess.check_output(["pdftotext", str(pdf), "-"], text=True)
                    self.assertIn(title, " ".join(text.split()))
                    self.assertNotIn("??", text)  # unresolved LaTeX reference
                    if source == "article.qmd":
                        self.assertIn("Supported bundle tool catalog", text)

    def test_matplotlib_project_style_renders_scoped_group_mapping(self):
        if importlib.util.find_spec("matplotlib") is None:
            self.skipTest("matplotlib is required for the selected style rendering check")
        import warnings
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np
        from matplotlib.colors import to_rgb

        source = ROOT / "plugin/assets/visualize/project/matplotlib/pse.mplstyle"
        x = np.linspace(0, 1, 41)
        observed_x = x[::8].copy()
        curves = [np.exp(-x) + group for group in range(4)]
        observations = [y[::8].copy() + 0.03 for y in curves]
        deck = {
            "figure.figsize": (12, 5), "font.size": 22, "axes.labelsize": 22,
            "axes.titlesize": 24, "xtick.labelsize": 20, "ytick.labelsize": 20,
            "legend.fontsize": 20, "lines.linewidth": 2.5, "lines.markersize": 8,
        }
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            style = project / "docs/scientific/figures/pse.mplstyle"
            style.parent.mkdir(parents=True)
            shutil.copyfile(source, style)
            with warnings.catch_warnings(record=True) as caught, self.assertNoLogs("matplotlib", level="WARNING"):
                warnings.simplefilter("always")
                loaded = matplotlib.rc_params_from_file(style, fail_on_error=True, use_default_template=False)
                before = {key: plt.rcParams[key] for key in loaded}
                for name, overrides in (("manuscript", {}), ("deck", deck)):
                    with self.subTest(placement=name), plt.style.context(style):
                        plt.rcParams.update(overrides)
                        groups = dict(zip(range(4), plt.rcParams["axes.prop_cycle"]))
                        background = np.array(to_rgb(plt.rcParams["axes.facecolor"]))
                        def luminance(rgb):
                            linear = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
                            return float(linear @ [0.2126, 0.7152, 0.0722])
                        for entry in groups.values():
                            light, dark = sorted((luminance(np.array(to_rgb(entry["color"]))), luminance(background)))
                            self.assertGreaterEqual((dark + 0.05) / (light + 0.05), 3)
                        fig, ax = plt.subplots()
                        try:
                            lines, points = [], []
                            for group, entry in groups.items():
                                curve_style = {**entry, "marker": "None"}
                                point_style = {**entry, "linestyle": "None"}
                                line, = ax.plot(x, curves[group], **curve_style)
                                point, = ax.plot(observed_x, observations[group], **point_style)
                                lines.append(line)
                                points.append(point)
                                np.testing.assert_array_equal(x, line.get_xdata())
                                np.testing.assert_array_equal(curves[group], line.get_ydata())
                                np.testing.assert_array_equal(observed_x, point.get_xdata())
                                np.testing.assert_array_equal(observations[group], point.get_ydata())
                                self.assertEqual("None", line.get_marker())
                                self.assertEqual("None", point.get_linestyle())
                                self.assertEqual(line.get_color(), point.get_color())
                                self.assertEqual("none", point.get_markerfacecolor())
                            self.assertEqual(4, len({line.get_linestyle() for line in lines}))
                            self.assertEqual(4, len({point.get_marker() for point in points}))
                            ax.set_xlabel("Time (s)")
                            ax.set_ylabel("Synthetic response (mol kg⁻¹)")
                            for extension in ("png", "pdf"):
                                output = project / f"{name}.{extension}"
                                fig.savefig(output)
                                self.assertGreater(output.stat().st_size, 0)
                            np.testing.assert_array_equal(fig.get_size_inches(), overrides.get("figure.figsize", (3.4, 2.55)))
                            self.assertEqual(overrides.get("font.size", 10), plt.rcParams["font.size"])
                        finally:
                            plt.close(fig)
                    self.assertEqual(before, {key: plt.rcParams[key] for key in loaded})
                project_override = project / "project.mplstyle"
                project_override.write_text("font.size: 13\nlines.linewidth: 2\n")
                with plt.style.context([style, project_override]):
                    self.assertEqual(13, plt.rcParams["font.size"])
                    self.assertEqual(2, plt.rcParams["lines.linewidth"])
                self.assertEqual(before, {key: plt.rcParams[key] for key in loaded})
                self.assertEqual([], [str(warning.message) for warning in caught])


if __name__ == "__main__":
    unittest.main()
