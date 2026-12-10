from __future__ import annotations

import base64
import csv
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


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
        # build.py does not auto-download without --download; skip if no usable Typst exists.
        if not shutil.which("typst") and not (Path.home() / ".local/bin/typst-0.15.1").is_file():
            self.skipTest("typst >= 0.15 is unavailable")
        for tool in ("kpsewhich", "pdffonts", "pdfimages", "pdftotext"):
            if not shutil.which(tool):
                self.skipTest(f"{tool} is unavailable")
        for font in ("lmroman10-regular.otf", "latinmodern-math.otf"):
            if subprocess.run(["kpsewhich", font], capture_output=True).returncode:
                self.skipTest(f"{font} is unavailable")

        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory) / "process-symbols"
            # Leave the committed PDFs behind so only a fresh build can satisfy the checks.
            shutil.copytree(ROOT / "plugin/assets/visualize/process-symbols", project,
                            ignore=shutil.ignore_patterns("*.pdf", "*.png"))
            sources = [project / "gallery.typ", *sorted((project / "examples").glob("*.typ"))]
            self.assertGreaterEqual(len(sources), 4)
            for source in sources:
                with self.subTest(figure=source.name):
                    build = subprocess.run(
                        [sys.executable, "scripts/build.py", "--check", str(source.relative_to(project))],
                        cwd=project, capture_output=True, text=True,
                    )
                    if "failed to download package" in build.stderr:
                        self.skipTest(f"CeTZ is not cached and cannot be downloaded: {build.stderr}")
                    self.assertEqual(0, build.returncode, build.stdout + build.stderr)
                    self.assertGreater(source.with_suffix(".pdf").stat().st_size, 0)

            # Image-bearing fixture must compile (leaving PDF on disk) and fail --check.
            pixel_png = base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
            )
            (project / "pixel.png").write_bytes(pixel_png)
            image_typ = project / "raster_fixture.typ"
            image_typ.write_text(
                '#import "lib.typ": flowsheet, unit-label\n'
                '#set page(width: auto, height: auto, margin: 4pt)\n'
                '#stack(flowsheet({ unit-label((0, 0), [Raster check]) }), image("pixel.png", width: 8pt))\n',
                encoding="utf-8",
            )
            raster_run = subprocess.run(
                [sys.executable, "scripts/build.py", "--check", image_typ.name],
                cwd=project, capture_output=True, text=True,
            )
            self.assertNotEqual(0, raster_run.returncode)
            self.assertIn("raster_fixture.pdf", raster_run.stderr)
            self.assertIn("raster image", raster_run.stderr)
            self.assertTrue(image_typ.with_suffix(".pdf").is_file())

            # Named-anchor crossing: one real gap and one terminal arrow per route.
            crossing_typ = project / "crossing_fixture.typ"
            crossing_typ.write_text(
                '#import "lib.typ": flowsheet, stirred-tank, ortho-stream, crossing-bridge, unit-label\n'
                '#set page(width: auto, height: auto, margin: 4pt)\n'
                '#flowsheet({\n'
                '  stirred-tank((0, 0), "a")\n'
                '  stirred-tank((120, 0), "b")\n'
                '  ortho-stream("a.outlet", "b.inlet", kind: "aqueous")\n'
                '  ortho-stream(\n'
                '    (60, -35), (60, 35), kind: "organic",\n'
                '    breaks: (crossing-bridge((horizontal: (60, 0), vertical: "a.outlet"), gap: 8),),\n'
                '  )\n'
                '  unit-label((60, -45), [Crossing])\n'
                '})\n',
                encoding="utf-8",
            )
            crossing_run = subprocess.run(
                [sys.executable, "scripts/build.py", "--check", crossing_typ.name],
                cwd=project, capture_output=True, text=True,
            )
            self.assertEqual(0, crossing_run.returncode, crossing_run.stdout + crossing_run.stderr)
            # Compile to SVG to count open stream legs and terminal stealth arrowheads directly.
            typst_bin = shutil.which("typst") or str(Path.home() / ".local/bin/typst-0.15.1")
            font_dirs = list(dict.fromkeys(
                str(Path(subprocess.check_output(["kpsewhich", f], text=True).strip()).parent)
                for f in ("lmroman10-regular.otf", "latinmodern-math.otf")
            ))
            svg_out = project / "crossing_fixture.svg"
            svg_cmd = [typst_bin, "compile", "--root", str(project), "--format", "svg",
                       "--ignore-system-fonts", "--ignore-embedded-fonts"]
            for directory_path in font_dirs:
                svg_cmd += ["--font-path", directory_path]
            svg_cmd += ["--", str(crossing_typ), str(svg_out)]
            svg_run = subprocess.run(svg_cmd, cwd=project, capture_output=True, text=True)
            self.assertEqual(0, svg_run.returncode, svg_run.stdout + svg_run.stderr)
            svg_text = svg_out.read_text(encoding="utf-8")
            def count_legs_and_arrows(hex_color: str) -> tuple[int, int]:
                stroked = re.findall(rf'<path[^>]+stroke="{hex_color}"[^>]+d="([^"]+)"', svg_text, re.I)
                open_legs = [d for d in stroked if not d.strip().endswith("Z")]
                arrows = [d for d in stroked if d.strip().endswith("Z")]
                return len(open_legs), len(arrows)
            # Continuous aqueous stream: 1 open leg, 1 terminal arrowhead.
            self.assertEqual((1, 1), count_legs_and_arrows("#0072b2"))
            # Broken organic stream: 2 open legs (one real gap), 1 terminal arrowhead.
            self.assertEqual((2, 1), count_legs_and_arrows("#d55e00"))

            def compile_svg(typ_file: Path) -> str:
                out_svg = typ_file.with_suffix(".svg")
                cmd = [typst_bin, "compile", "--root", str(project), "--format", "svg",
                       "--ignore-system-fonts", "--ignore-embedded-fonts"]
                for directory_path in font_dirs:
                    cmd += ["--font-path", directory_path]
                cmd += ["--", str(typ_file), str(out_svg)]
                res = subprocess.run(cmd, cwd=project, capture_output=True, text=True)
                self.assertEqual(0, res.returncode, res.stdout + res.stderr)
                return out_svg.read_text(encoding="utf-8")

            # Crossing gap encroaching on terminal arrow clearance must fail fast; exact clearance succeeds.
            near_end_typ = project / "near_end_crossing.typ"
            near_end_typ.write_text(
                '#import "lib.typ": flowsheet, ortho-stream, crossing-bridge\n'
                '#set page(width: auto, height: auto, margin: 4pt)\n'
                '#flowsheet({\n'
                '  ortho-stream((0, 0), (20, 0), kind: "aqueous",\n'
                '    breaks: (crossing-bridge((16.9, 0), gap: 6),))\n'
                '})\n',
                encoding="utf-8",
            )
            near_end_run = subprocess.run(
                [sys.executable, "scripts/build.py", near_end_typ.name],
                cwd=project, capture_output=True, text=True,
            )
            self.assertNotEqual(0, near_end_run.returncode)
            self.assertIn("terminal arrow clearance", near_end_run.stderr)

            clear_end_typ = project / "clear_end_crossing.typ"
            clear_end_typ.write_text(
                '#import "lib.typ": flowsheet, ortho-stream, crossing-bridge\n'
                '#set page(width: auto, height: auto, margin: 4pt)\n'
                '#flowsheet({\n'
                '  ortho-stream((0, 0), (20, 0), kind: "aqueous",\n'
                '    breaks: (crossing-bridge((11, 0), gap: 6),))\n'
                '})\n',
                encoding="utf-8",
            )
            clear_svg = compile_svg(clear_end_typ)
            clear_stroked = re.findall(r'<path[^>]+stroke="#0072b2"[^>]+d="([^"]+)"', clear_svg, re.I)
            self.assertEqual(2, sum(1 for d in clear_stroked if not d.strip().endswith("Z")))
            self.assertEqual(1, sum(1 for d in clear_stroked if d.strip().endswith("Z")))

            # Normal state preserves caller-inherited text color; active/muted still override.
            color_typ = project / "normal_text_color.typ"
            color_typ.write_text(
                '#import "lib.typ": draw, unit-label, process-block, control-loop\n'
                '#import "@preview/cetz:0.5.3": canvas\n'
                '#set page(width: auto, height: auto, margin: 4pt)\n'
                '#set text(font: "Latin Modern Roman", size: 8.5pt, fill: rgb("#aa1122"))\n'
                '#canvas(length: 1pt, {\n'
                '  unit-label((0, 0), [Inherited])\n'
                '  process-block((60, 0), "blk", [Block])\n'
                '  control-loop((120, 0), "TIC")\n'
                '  unit-label((0, -25), [Active], state: "active")\n'
                '  unit-label((60, -25), [Muted], state: "muted")\n'
                '})\n',
                encoding="utf-8",
            )
            color_svg = compile_svg(color_typ).lower()
            self.assertIn('fill="#aa1122"', color_svg)
            self.assertIn('fill="#0072b2"', color_svg)
            self.assertIn('fill="#525c64"', color_svg)
            self.assertNotIn('fill="#202830"', color_svg)

            # Unlabeled dz-slice still renders both slice lines and the thickness bracket without text.
            slice_typ = project / "unlabeled_dz_slice.typ"
            slice_typ.write_text(
                '#import "lib.typ": flowsheet, dz-slice\n'
                '#set page(width: auto, height: auto, margin: 4pt)\n'
                '#flowsheet({ dz-slice((0, 0), label: none) })\n',
                encoding="utf-8",
            )
            slice_svg = compile_svg(slice_typ)
            self.assertEqual(3, len(re.findall(r'<path[^>]+stroke="#697680"', slice_svg, re.I)))
            self.assertNotIn("<use ", slice_svg)

            # Single-source stream spec: removing one entry from stream-specs removes badge and table row.
            trimmed_typ = project / "examples/highlighted-hmb-trimmed.typ"
            orig_hmb_src = (project / "examples/highlighted-hmb.typ").read_text(encoding="utf-8")
            trimmed_src, count = re.subn(
                r'\s*\(id: "S5",[^\n]*\),\n', "\n", orig_hmb_src, count=1
            )
            self.assertEqual(1, count)
            trimmed_typ.write_text(trimmed_src, encoding="utf-8")
            trimmed_run = subprocess.run(
                [sys.executable, "scripts/build.py", "--check", str(trimmed_typ.relative_to(project))],
                cwd=project, capture_output=True, text=True,
            )
            self.assertEqual(0, trimmed_run.returncode, trimmed_run.stdout + trimmed_run.stderr)
            trimmed_text = subprocess.check_output(
                ["pdftotext", "-layout", str(trimmed_typ.with_suffix(".pdf")), "-"], text=True
            )
            self.assertNotIn("S5", trimmed_text)
            self.assertNotIn("24.10", trimmed_text)
            self.assertIn("S4", trimmed_text)

            # CSV/JSON H&MB parity, retained value propagation, and duplicate/unknown ID failures.
            csv_pdf = project / "examples/highlighted-hmb.pdf"
            csv_text = subprocess.check_output(["pdftotext", "-layout", str(csv_pdf), "-"], text=True)
            self.assertIn("5.20", csv_text)
            self.assertIn("0.0", csv_text)
            self.assertIn("\u2014", csv_text)

            with (project / "examples/highlighted-hmb.csv").open(encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
            json_rows = [
                {k: (None if v == "" else v) for k, v in row.items()}
                for row in rows
            ]
            (project / "examples/highlighted-hmb.json").write_text(json.dumps(json_rows), encoding="utf-8")
            json_typ = project / "examples/highlighted-hmb-json.typ"
            json_typ.write_text(
                (project / "examples/highlighted-hmb.typ").read_text(encoding="utf-8").replace(
                    'csv("highlighted-hmb.csv", row-type: dictionary)',
                    'json("highlighted-hmb.json")',
                ),
                encoding="utf-8",
            )
            json_run = subprocess.run(
                [sys.executable, "scripts/build.py", "--check", str(json_typ.relative_to(project))],
                cwd=project, capture_output=True, text=True,
            )
            self.assertEqual(0, json_run.returncode, json_run.stdout + json_run.stderr)
            json_text = subprocess.check_output(
                ["pdftotext", "-layout", str(json_typ.with_suffix(".pdf")), "-"], text=True
            )
            self.assertEqual(csv_text, json_text)

            # Mutating one retained value in CSV changes the rendered table text.
            mutated_csv = (project / "examples/highlighted-hmb.csv").read_text(encoding="utf-8").replace("5.20", "6.45", 1)
            (project / "examples/highlighted-hmb.csv").write_text(mutated_csv, encoding="utf-8")
            mutated_run = subprocess.run(
                [sys.executable, "scripts/build.py", "--check", "examples/highlighted-hmb.typ"],
                cwd=project, capture_output=True, text=True,
            )
            self.assertEqual(0, mutated_run.returncode, mutated_run.stdout + mutated_run.stderr)
            mutated_text = subprocess.check_output(["pdftotext", "-layout", str(csv_pdf), "-"], text=True)
            self.assertIn("6.45", mutated_text)
            self.assertNotIn("5.20", mutated_text)

            # Duplicate stream_id failure.
            dup_typ = project / "dup_hmb.typ"
            dup_typ.write_text(
                '#import "lib.typ": hmb-data, hmb-table\n'
                '#let d = hmb-data(((stream_id: "S1", flow: "1.0"), (stream_id: "S1", flow: "2.0")))\n'
                '#hmb-table(d, (("flow", [Flow]),))\n',
                encoding="utf-8",
            )
            dup_run = subprocess.run(
                [sys.executable, "scripts/build.py", dup_typ.name],
                cwd=project, capture_output=True, text=True,
            )
            self.assertNotEqual(0, dup_run.returncode)
            self.assertIn("duplicate stream_id", dup_run.stderr)

            # Unknown stream_id failure.
            unknown_typ = project / "unknown_hmb.typ"
            unknown_typ.write_text(
                '#import "lib.typ": flowsheet, hmb-data, stream-badge\n'
                '#let d = hmb-data(((stream_id: "S1", flow: "1.0"),))\n'
                '#flowsheet({ stream-badge((0, 0), "S99", d) })\n',
                encoding="utf-8",
            )
            unknown_run = subprocess.run(
                [sys.executable, "scripts/build.py", unknown_typ.name],
                cwd=project, capture_output=True, text=True,
            )
            self.assertNotEqual(0, unknown_run.returncode)
            self.assertIn("unknown stream_id", unknown_run.stderr)

            # Whitespace-padded stream_id is normalized consistently across hmb-data, stream-badge, and hmb-table.
            padded_typ = project / "padded_hmb.typ"
            padded_typ.write_text(
                '#import "lib.typ": flowsheet, hmb-data, stream-badge, hmb-table\n'
                '#set page(width: auto, height: auto, margin: 4pt)\n'
                '#let d = hmb-data(((stream_id: " S1 ", flow: "1.25"),))\n'
                '#stack(flowsheet({ stream-badge((0, 0), " S1 ", d) }), hmb-table(d, (("flow", [Flow]),), ids: (" S1 ",)))\n',
                encoding="utf-8",
            )
            padded_run = subprocess.run(
                [sys.executable, "scripts/build.py", "--check", padded_typ.name],
                cwd=project, capture_output=True, text=True,
            )
            self.assertEqual(0, padded_run.returncode, padded_run.stdout + padded_run.stderr)
            padded_text = subprocess.check_output(
                ["pdftotext", "-layout", str(padded_typ.with_suffix(".pdf")), "-"], text=True
            )
            self.assertIn("S1", padded_text)
            self.assertIn("1.25", padded_text)

            padded_dup_typ = project / "padded_dup_hmb.typ"
            padded_dup_typ.write_text(
                '#import "lib.typ": hmb-data, hmb-table\n'
                '#let d = hmb-data(((stream_id: "S1", flow: "1.0"),))\n'
                '#hmb-table(d, (("flow", [Flow]),), ids: ("S1", " S1 "))\n',
                encoding="utf-8",
            )
            padded_dup_run = subprocess.run(
                [sys.executable, "scripts/build.py", padded_dup_typ.name],
                cwd=project, capture_output=True, text=True,
            )
            self.assertNotEqual(0, padded_dup_run.returncode)
            self.assertIn("duplicate stream_id", padded_dup_run.stderr)

    def test_latex_figure_styles_and_recipes_compile(self):
        for tool in ("latexmk", "lualatex", "kpsewhich"):
            if not shutil.which(tool):
                self.skipTest(f"{tool} is unavailable")
        for package in ("tikz.sty", "pgfplots.sty", "tcolorbox.sty", "forest.sty", "circuitikz.sty"):
            if subprocess.run(["kpsewhich", package], capture_output=True).returncode:
                self.skipTest(f"{package} is unavailable")

        styles = ROOT / "plugin/assets/visualize/project/latex/figure-styles.tex"
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            shutil.copyfile(styles, project / "styles.tex")
            (project / "retained_sweep.csv").write_text(
                "T_K,conv_model,conv_obs,sel_model,sel_obs\n"
                "300,0.42,0.41,0.92,0.91\n"
                "340,0.73,0.72,0.83,0.84\n"
                "380,0.91,0.90,0.68,0.69\n",
                encoding="utf-8",
            )
            (project / "retained_binodal.csv").write_text(
                "xA,xB,xC\n0.10,0.05,0.85\n0.40,0.40,0.20\n0.90,0.03,0.07\n",
                encoding="utf-8",
            )
            (project / "retained_tie.csv").write_text(
                "xA_obs,xB_obs,xC_obs\n0.12,0.12,0.76\n0.50,0.36,0.14\n",
                encoding="utf-8",
            )

            # Base TikZ + PGFPlots only (no optional recipe packages).
            (project / "base-only.tex").write_text(r"""
\documentclass[11pt]{article}
\usepackage{tikz}
\usetikzlibrary{arrows.meta}
\usepackage{pgfplots}
\pgfplotsset{compat=1.18}
\input{styles.tex}
\begin{document}
\begin{center}
\begin{tikzpicture}
  \node[pse node] (a) {Feed};
  \node[pse node] (b) at (4,0) {Product};
  \draw[pse arrow] (a) -- (b);
\end{tikzpicture}
\end{center}

\begin{center}
\begin{tikzpicture}
  \begin{axis}[pse axis, xlabel={$T$ (K)}, ylabel={Conversion (--)}]
    \addplot[pse model] table[col sep=comma, x=T_K, y=conv_model] {retained_sweep.csv};
    \addplot[pse data] table[col sep=comma, x=T_K, y=conv_obs] {retained_sweep.csv};
  \end{axis}
\end{tikzpicture}
\end{center}
\end{document}
""", encoding="utf-8")

            # All five recipes together.
            (project / "tikz-recipes.tex").write_text(r"""
\documentclass[11pt]{article}
\usepackage[margin=2.2cm]{geometry}
\usepackage{tikz}
\usetikzlibrary{arrows.meta}
\usepackage{tcolorbox}
\usepackage{forest}
\usepackage{circuitikz}
\usepackage{pgfplots}
\pgfplotsset{compat=1.18}
\usepgfplotslibrary{groupplots,ternary}
\input{styles.tex}
\begin{document}
\begin{tcolorbox}[pse takeaway, title={Design takeaway}]
  Heat integration reduces external steam duty by 28\% at the pinch approach
  ($\Delta T_{\min} = 10\,\mathrm{K}$).
\end{tcolorbox}

\begin{tcolorbox}[pse equation, title={Differential column balance}]
  \[\frac{\mathrm{d}(G y_i)}{\mathrm{d}z} = -K_G a \,(p_i - p_i^*)\]
\end{tcolorbox}

\begin{center}
\begin{forest}
  pse decision tree
  [Feed conditioning [Clarification [Membrane\\polishing] [Ion exchange]] [Thermal\\evaporation [Single effect]]]
\end{forest}
\end{center}

\begin{center}
\begin{circuitikz}[pse circuit]
  \draw (0,0) node[left] {In}
    to[R, l=$R_\mathrm{s}$, o-] (2.2,0) coordinate (mid)
    -- (2.2,0.85) to[R, l=$R_\mathrm{ct}$] (5.0,0.85) -- (5.0,0)
    (mid) -- (2.2,-0.85) to[C, l_=$C_\mathrm{dl}$] (5.0,-0.85) -- (5.0,0)
    to[short, -o] (6.2,0) node[right] {Out};
\end{circuitikz}
\end{center}

\newpage
\begin{center}
\begin{tikzpicture}
  \begin{groupplot}[
    pse group axis,
    group style={group size=2 by 1, horizontal sep=18mm},
    width=0.44\linewidth,
    height=4.4cm,
    xlabel={$T$ (K)},
  ]
    \nextgroupplot[ylabel={Conversion (--)}, legend pos=south east]
      \addplot[pse model] table[col sep=comma, x=T_K, y=conv_model] {retained_sweep.csv};
      \addplot[pse data] table[col sep=comma, x=T_K, y=conv_obs] {retained_sweep.csv};
      \legend{Model, Obs.}
    \nextgroupplot[ylabel={Selectivity (--)}]
      \addplot[pse model] table[col sep=comma, x=T_K, y=sel_model] {retained_sweep.csv};
      \addplot[pse data] table[col sep=comma, x=T_K, y=sel_obs] {retained_sweep.csv};
  \end{groupplot}
\end{tikzpicture}
\end{center}

\begin{center}
\begin{tikzpicture}
  \begin{ternaryaxis}[
    pse ternary axis,
    xlabel={Solvent $x_A$ (mol/mol)},
    ylabel={Solute $x_B$ (mol/mol)},
    zlabel={Diluent $x_C$ (mol/mol)},
  ]
    \addplot3[pse model] table[col sep=comma, x=xA, y=xB, z=xC] {retained_binodal.csv};
    \addplot3[pse data] table[col sep=comma, x=xA_obs, y=xB_obs, z=xC_obs] {retained_tie.csv};
  \end{ternaryaxis}
\end{tikzpicture}
\end{center}
\end{document}
""", encoding="utf-8")

            for tex_name in ("base-only.tex", "tikz-recipes.tex"):
                with self.subTest(document=tex_name):
                    run = subprocess.run(
                        ["latexmk", "-lualatex", "-interaction=nonstopmode", "-halt-on-error", tex_name],
                        cwd=project, capture_output=True, text=True,
                    )
                    self.assertEqual(0, run.returncode, run.stdout[-3000:] + run.stderr[-3000:])
                    log = (project / Path(tex_name).with_suffix(".log")).read_text(encoding="utf-8", errors="replace")
                    self.assertNotIn("Overfull", log)
                    self.assertNotIn("Undefined control sequence", log)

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
            style = project / "docs/pse/figures/pse.mplstyle"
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

    def test_pse_beamer_style_renders_textwidth_vector_pdf_with_slide_type_sizes(self):
        for module in ("matplotlib", "pymupdf"):
            if importlib.util.find_spec(module) is None:
                self.skipTest(f"{module} is required for the Beamer style rendering check")
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np
        import pymupdf

        styles_dir = ROOT / "plugin/assets/visualize/project/matplotlib"
        spec = importlib.util.spec_from_file_location("pse_plots_beamer", ROOT / "plugin/assets/visualize/pse_plots.py")
        pse_plots = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pse_plots)
        for preset, overlay in (("article", None), ("beamer", "pse-beamer.mplstyle"),
                                ("deck", "pse-deck.mplstyle"), ("serif", "pse-serif.mplstyle")):
            names = [path.name for path in pse_plots.style_paths(styles_dir, preset)]
            self.assertEqual(["pse.mplstyle", *([overlay] if overlay else [])], names)
        with self.assertRaises(ValueError):
            pse_plots.style_paths(styles_dir, "poster")

        # Beamer \textwidth from deck-header.tex: 16 cm 16:9 frame minus its left and right text margins.
        header = (ROOT / "plugin/assets/visualize/project/beamer/deck-header.tex").read_text(encoding="utf-8")
        margins = [float(m) for m in re.findall(r"text margin (?:left|right)=([0-9.]+)cm", header)]
        self.assertEqual(2, len(margins))
        textwidth_cm = 16.0 - sum(margins)
        self.assertAlmostEqual(14.5, textwidth_cm)

        # A customized project base (copied pse.mplstyle with journal sizes) must not shrink deck typography.
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            project_styles = out / "styles"
            shutil.copytree(styles_dir, project_styles)
            with (project_styles / "pse.mplstyle").open("a", encoding="utf-8") as base_style:
                base_style.write("\nfont.size: 7\nxtick.labelsize: 6\nytick.labelsize: 6\naxes.labelsize: 7\n")
            with plt.style.context(pse_plots.style_paths(project_styles, "beamer")):
                self.assertEqual("#0072b2", plt.rcParams["axes.prop_cycle"].by_key()["color"][0].lower())
                fig, ax = plt.subplots()
                try:
                    x = np.linspace(0.0, 1.0, 41)
                    for group, entry in zip(range(3), plt.rcParams["axes.prop_cycle"]):
                        ax.plot(x, np.exp(-x) + group, **{**entry, "marker": "None"}, label=f"Case {group + 1}")
                    ax.set_xlabel("Absorber height (m)")
                    ax.set_ylabel("Loading (mol/mol)")
                    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0))
                    pdf = out / "beamer-plot.pdf"
                    fig.savefig(pdf)
                finally:
                    plt.close(fig)

            with pymupdf.open(pdf) as doc:
                page = doc[0]
                # Figure width equals \textwidth (14.5 cm = 411.02 bp) to 0.01 cm, so width=\textwidth scales by
                # 1.000 and 10 pt labels stay 10 pt on the slide; the slot is 6 cm tall.
                self.assertAlmostEqual(textwidth_cm, page.rect.width / 72.0 * 2.54, delta=0.01)
                self.assertAlmostEqual(6.0, page.rect.height / 72.0 * 2.54, delta=0.05)
                placement_scale = (textwidth_cm / 2.54 * 72.0) / page.rect.width
                fonts = page.get_fonts(full=True)
                self.assertTrue(fonts)
                self.assertTrue(all(font[1] == "ttf" and font[2] != "Type3" for font in fonts), fonts)
                sizes = {
                    span["text"]: round(span["size"], 1)
                    for block in page.get_text("dict")["blocks"]
                    for line in block.get("lines", ())
                    for span in line["spans"]
                }
            self.assertEqual(10.0, sizes["Absorber height (m)"])
            self.assertEqual(10.0, round(sizes["Loading (mol/mol)"] * placement_scale, 1))
            self.assertEqual(9.0, sizes["Case 1"])
            self.assertEqual(9.0, sizes["0.0"])

            qa = subprocess.run(
                [sys.executable, str(ROOT / "plugin/scripts/visualize/latex_visual_qa.py"), str(pdf),
                 "--profile", "standalone", "--output-dir", str(out / "qa"), "--dpi", "100"],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(0, qa.returncode, qa.stdout + qa.stderr)
            self.assertEqual([], json.loads((out / "qa/report.json").read_text())["issues"])

    def test_matplotlib_overlays_and_pse_plots(self):
        if importlib.util.find_spec("matplotlib") is None:
            self.skipTest("matplotlib is required for overlay and pse_plots checks")
        import matplotlib
        matplotlib.use("Agg")
        from matplotlib import font_manager
        import matplotlib.pyplot as plt
        import numpy as np

        helper_path = ROOT / "plugin/assets/visualize/pse_plots.py"
        styles_dir = ROOT / "plugin/assets/visualize/project/matplotlib"
        base = styles_dir / "pse.mplstyle"
        deck = styles_dir / "pse-deck.mplstyle"
        serif = styles_dir / "pse-serif.mplstyle"

        # Cold import in a fresh subprocess with empty MPLCONFIGDIR must not import matplotlib,
        # invoke subprocesses (e.g. fc-list), or write font caches.
        with tempfile.TemporaryDirectory() as cold_dir:
            mpl_config = Path(cold_dir) / "mplconfig"
            mpl_config.mkdir()
            cold_env = dict(os.environ, MPLCONFIGDIR=str(mpl_config))
            cold_probe = (
                "import importlib.util, subprocess, sys\n"
                "def _forbid(*a, **kw):\n"
                "    raise AssertionError(f'unexpected subprocess on import: {a!r}')\n"
                "subprocess.Popen = _forbid\n"
                "spec = importlib.util.spec_from_file_location('pse_plots_cold', sys.argv[1])\n"
                "mod = importlib.util.module_from_spec(spec)\n"
                "spec.loader.exec_module(mod)\n"
                "mod.style_paths(sys.argv[2], 'beamer')\n"
                "assert 'matplotlib' not in sys.modules, 'matplotlib imported on cold load'\n"
            )
            cold_run = subprocess.run(
                [sys.executable, "-c", cold_probe, str(helper_path), str(styles_dir)],
                env=cold_env, capture_output=True, text=True,
            )
            self.assertEqual(0, cold_run.returncode, cold_run.stdout + cold_run.stderr)
            self.assertEqual([], list(mpl_config.iterdir()))

        rc_before_import = dict(plt.rcParams)
        spec = importlib.util.spec_from_file_location("pse_plots_test_mod", helper_path)
        pse_plots = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pse_plots)
        # Importing pse_plots must not mutate global rcParams.
        self.assertEqual(rc_before_import["font.family"], plt.rcParams["font.family"])
        self.assertEqual(rc_before_import["font.size"], plt.rcParams["font.size"])

        # Style scoping and deck effective sizes.
        with plt.style.context([base, deck]):
            self.assertEqual([12.0, 5.0], list(plt.rcParams["figure.figsize"]))
            self.assertEqual(22.0, plt.rcParams["font.size"])
            self.assertEqual(22.0, plt.rcParams["axes.labelsize"])
            self.assertEqual(24.0, plt.rcParams["axes.titlesize"])
            self.assertEqual(20.0, plt.rcParams["xtick.labelsize"])
            self.assertEqual(20.0, plt.rcParams["ytick.labelsize"])
            self.assertEqual(20.0, plt.rcParams["legend.fontsize"])
            self.assertEqual(2.5, plt.rcParams["lines.linewidth"])
            self.assertEqual(8.0, plt.rcParams["lines.markersize"])
            self.assertEqual(42, plt.rcParams["pdf.fonttype"])
        self.assertEqual(rc_before_import["font.size"], plt.rcParams["font.size"])

        # Latin Modern fallback returns False when unavailable.
        with mock.patch.object(pse_plots.shutil, "which", return_value=None), \
             mock.patch.object(font_manager, "findfont", side_effect=ValueError("missing")):
            self.assertFalse(pse_plots.register_latin_modern())

        # Latin Modern resolution when kpsewhich finds lmroman10-regular.otf.
        resolved = pse_plots.register_latin_modern()
        if shutil.which("kpsewhich") and subprocess.run(
            ["kpsewhich", "lmroman10-regular.otf"], capture_output=True
        ).returncode == 0:
            self.assertTrue(resolved)

        with tempfile.TemporaryDirectory() as directory, plt.style.context([base, serif]):
            out = Path(directory)

            # 1. Cost bridge with negative delta and exact closing total.
            fig, ax = plt.subplots(figsize=(6.0, 3.2))
            try:
                returned = pse_plots.cost_bridge(
                    ax,
                    40.0,
                    [("Membrane", 8.0), ("Heat rec.", -5.0), ("Power", 2.0)],
                    start_label="Base",
                    end_label="Total",
                )
                self.assertIs(returned, ax)
                bars = list(ax.patches)
                self.assertEqual(5, len(bars))
                self.assertAlmostEqual(40.0, bars[0].get_height())
                self.assertAlmostEqual(0.0, bars[0].get_y())
                # Negative delta bar starts at 43.0 with height 5.0 and is hatched.
                self.assertAlmostEqual(43.0, bars[2].get_y())
                self.assertAlmostEqual(5.0, bars[2].get_height())
                self.assertTrue(bars[2].get_hatch())
                self.assertFalse(bars[1].get_hatch())
                # Closing total bar starts at 0 and equals 40 + 8 - 5 + 2 = 45.
                self.assertAlmostEqual(0.0, bars[-1].get_y())
                self.assertAlmostEqual(45.0, bars[-1].get_height())
                ax.set_ylabel("Levelized cost ($/t)")
                serif_pdf = out / "cost_bridge_serif.pdf"
                fig.savefig(serif_pdf)
            finally:
                plt.close(fig)

            if shutil.which("pdffonts") and shutil.which("pdftotext"):
                fonts = [
                    line for line in subprocess.check_output(["pdffonts", str(serif_pdf)], text=True).splitlines()[2:]
                    if line.strip()
                ]
                self.assertTrue(fonts)
                for row in fonts:
                    self.assertNotIn("Type 3", row)
                    self.assertEqual("yes", row.split()[-5], f"font not embedded: {row}")
                text = subprocess.check_output(["pdftotext", str(serif_pdf), "-"], text=True)
                self.assertIn("Membrane", text)
                self.assertIn("Total", text)

            # 2. Tornado sorting with tie preservation, regime boundaries, x-margin clearance, and pre-inverted axes.
            for pre_invert in (False, True):
                fig, ax = plt.subplots(figsize=(6.0, 3.2))
                try:
                    if pre_invert:
                        ax.invert_yaxis()
                    pse_plots.tornado(
                        ax,
                        cases=[
                            ("Tie A", 48.0, 52.0),       # span 4.0
                            ("Widest", 44.0, 54.0),      # span 10.0
                            ("Tie B", 51.0, 47.0),       # span 4.0 (after Tie A)
                            ("Narrow", 49.0, 51.0),      # span 2.0
                        ],
                        baseline=50.0,
                        regimes=[("Target", 45.0, 48.5)],
                    )
                    tick_labels = [t.get_text() for t in ax.get_yticklabels()]
                    self.assertEqual(["Widest", "Tie A", "Tie B", "Narrow"], tick_labels)
                    self.assertTrue(ax.yaxis_inverted())
                    fig.canvas.draw()
                    # Top row ("Widest", y=0) must render above bottom row ("Narrow", y=3).
                    self.assertGreater(ax.transData.transform((50.0, 0))[1], ax.transData.transform((50.0, 3))[1])
                    # X-axis limits must pad past both extreme endpoints so markers are not clipped by spines.
                    x_lo, x_hi = ax.get_xlim()
                    self.assertLess(x_lo, 44.0)
                    self.assertGreater(x_hi, 54.0)
                    # Baseline line + two regime boundary lines exist at expected x coordinates.
                    vlines_x = [line.get_xdata()[0] for line in ax.get_lines() if len(line.get_xdata()) == 2 and line.get_xdata()[0] == line.get_xdata()[1]]
                    self.assertIn(50.0, vlines_x)
                    self.assertIn(45.0, vlines_x)
                    self.assertIn(48.5, vlines_x)
                    if not pre_invert:
                        fig.savefig(out / "tornado.pdf")
                finally:
                    plt.close(fig)

            # Shared-x multi-panel tornado: endpoint markers stay unclipped even if a sibling bar pins x-limit.
            fig, (ax_t, ax_s) = plt.subplots(2, 1, sharex=True, figsize=(6.0, 4.0))
            try:
                pse_plots.tornado(ax_t, cases=[("Widest", 44.0, 54.0)], baseline=50.0)
                ax_s.barh(0, 10.0, left=44.0)
                fig.canvas.draw()
                endpoint_lines = [line for line in ax_t.get_lines() if line.get_marker() in ("o", "s")]
                self.assertEqual(2, len(endpoint_lines))
                self.assertTrue(all(not line.get_clip_on() for line in endpoint_lines))
            finally:
                plt.close(fig)

            # 3. Gallery pages: 5 panels in 2x2 grid -> 2 pages, 4 visible then 1 visible + 3 hidden.
            drawn: list[str] = []
            items = ["P1", "P2", "P3", "P4", "P5"]
            pages = list(pse_plots.gallery_pages(
                items,
                lambda axis, item: (drawn.append(item), axis.plot([0, 1], [0, 1]), axis.set_title(item)),
                rows=2,
                cols=2,
            ))
            try:
                self.assertEqual(2, len(pages))
                self.assertEqual(items, drawn)
                self.assertEqual(4, sum(1 for a in pages[0].axes if a.get_visible()))
                self.assertEqual(1, sum(1 for a in pages[1].axes if a.get_visible()))
                self.assertEqual(3, sum(1 for a in pages[1].axes if not a.get_visible()))
                self.assertEqual("P5", pages[1].axes[0].get_title())
            finally:
                for page in pages:
                    plt.close(page)

            # 4. Benchmark comparison: order, out-of-interval points, pre-inverted axes, reference, validation.
            for pre_invert in (False, True):
                fig, ax = plt.subplots(figsize=(6.0, 3.0))
                try:
                    if pre_invert:
                        ax.invert_yaxis()
                    pse_plots.benchmark_comparison(
                        ax,
                        cases=[
                            ("First", 2.0, 1.8, 2.3),
                            ("Second", 2.5, None, None),
                            ("Outside high", 2.5, 1.8, 2.3),
                            ("Third", 1.7, 1.5, 1.9),
                        ],
                        reference=("Ref.", 2.1),
                    )
                    self.assertEqual(["First", "Second", "Outside high", "Third"], [t.get_text() for t in ax.get_yticklabels()])
                    self.assertTrue(ax.yaxis_inverted())
                    fig.canvas.draw()
                    self.assertGreater(ax.transData.transform((2.0, 0))[1], ax.transData.transform((2.0, 3))[1])
                    point_line = [line for line in ax.get_lines() if line.get_marker() == "o"][0]
                    np.testing.assert_allclose([2.0, 2.5, 2.5, 1.7], point_line.get_xdata())
                    np.testing.assert_allclose([0, 1, 2, 3], point_line.get_ydata())
                    ref_lines = [line for line in ax.get_lines() if line.get_label() == "Ref."]
                    self.assertEqual(1, len(ref_lines))
                    self.assertAlmostEqual(2.1, ref_lines[0].get_xdata()[0])
                    # Three interval bars correspond to First (1.8..2.3), Outside high (1.8..2.3), Third (1.5..1.9).
                    segments = ax.collections[0].get_segments()
                    self.assertEqual(3, len(segments))
                    np.testing.assert_allclose([1.8, 2.3], sorted(segments[0][:, 0]))
                    np.testing.assert_allclose([1.8, 2.3], sorted(segments[1][:, 0]))
                    np.testing.assert_allclose([1.5, 1.9], sorted(segments[2][:, 0]))
                    with self.assertRaises(ValueError):
                        pse_plots.benchmark_comparison(ax, [("Bad", 2.0, 1.8, None)])
                    with self.assertRaises(ValueError):
                        pse_plots.benchmark_comparison(ax, [("Inverted", 2.0, 2.3, 1.8)])
                finally:
                    plt.close(fig)

            # Wide dynamic-range log-axis interval must preserve exact 1e-12 lower bound without cancellation.
            fig, ax = plt.subplots(figsize=(6.0, 2.5))
            try:
                ax.set_xscale("log")
                pse_plots.benchmark_comparison(ax, cases=[("Wide", 1e-9, 1e-12, 1e5)])
                fig.canvas.draw()
                segs = ax.collections[0].get_segments()
                self.assertEqual(1, len(segs))
                self.assertEqual(1e-12, float(segs[0][0, 0]))
                self.assertEqual(1e5, float(segs[0][1, 0]))
                cap_lines = [line for line in ax.get_lines() if line.get_marker() == "|"]
                self.assertEqual(2, len(cap_lines))
                self.assertEqual(1e-12, float(cap_lines[0].get_xdata()[0]))
                self.assertEqual(1e5, float(cap_lines[1].get_xdata()[0]))
            finally:
                plt.close(fig)

    def test_touying_deck_poster_overflow_guards_and_flat_writing_install(self):
        if not shutil.which("typst") and not (Path.home() / ".local/bin/typst-0.15.1").is_file():
            self.skipTest("typst >= 0.15 is unavailable")
        for tool in ("kpsewhich", "pdffonts", "pdfinfo"):
            if not shutil.which(tool):
                self.skipTest(f"{tool} is unavailable")
        for font in ("lmroman10-regular.otf", "lmsans10-regular.otf", "lmmono10-regular.otf", "latinmodern-math.otf"):
            if subprocess.run(["kpsewhich", font], capture_output=True).returncode:
                self.skipTest(f"{font} is unavailable")

        touying_src = ROOT / "plugin/assets/visualize/project/touying"
        build_deck = touying_src / "build_deck.py"

        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)

            # 1. Public build path: 5-slide 16:9 worked-deck.typ with matching telemetry and 0 Type 3 fonts.
            deck_out = tmp / "deck-out"
            deck_run = subprocess.run(
                [sys.executable, str(build_deck), str(touying_src / "worked-deck.typ"), "--out-dir", str(deck_out)],
                cwd=ROOT, capture_output=True, text=True,
            )
            if "failed to download package" in deck_run.stderr:
                self.skipTest(f"Touying/Fletcher/Lilaq packages are not cached: {deck_run.stderr}")
            self.assertEqual(0, deck_run.returncode, deck_run.stdout + deck_run.stderr)

            deck_pdf = deck_out / "worked-deck.pdf"
            self.assertTrue(deck_pdf.is_file())
            self.assertTrue((deck_out / "worked-deck.deps.json").is_file())
            self.assertTrue((deck_out / "worked-deck.compile.log").is_file())
            info = subprocess.check_output(["pdfinfo", str(deck_pdf)], text=True)
            self.assertRegex(info, r"Pages:\s+5\b")
            width, height = re.search(r"Page size:\s+([\d.]+) x ([\d.]+)", info).groups()
            self.assertAlmostEqual(16 / 9, float(width) / float(height), places=3)

            telemetry = json.loads((deck_out / "worked-deck.telemetry.json").read_text(encoding="utf-8"))
            self.assertEqual(5, len(telemetry))
            self.assertEqual([1, 2, 3, 4, 5], [entry["slide"] for entry in telemetry])
            self.assertEqual("title", telemetry[0]["kind"])
            self.assertEqual("results", telemetry[4]["kind"])
            self.assertEqual(60, telemetry[4]["word_budget"])
            self.assertTrue(all(entry["within_budget"] for entry in telemetry))
            self.assertTrue(telemetry[4]["has_visual"])

            fonts_out = subprocess.check_output(["pdffonts", str(deck_pdf)], text=True)
            self.assertNotIn("Type 3", fonts_out)
            self.assertRegex(fonts_out, r"LMSans|LMRoman|LatinModernMath")

            # 2. Public build path: 1-page 48x36 in poster-template.typ.
            poster_out = tmp / "poster-out"
            poster_run = subprocess.run(
                [sys.executable, str(build_deck), "--poster", str(touying_src / "poster-template.typ"), "--out-dir", str(poster_out)],
                cwd=ROOT, capture_output=True, text=True,
            )
            self.assertEqual(0, poster_run.returncode, poster_run.stdout + poster_run.stderr)
            poster_pdf = poster_out / "poster-template.pdf"
            poster_info = subprocess.check_output(["pdfinfo", str(poster_pdf)], text=True)
            self.assertRegex(poster_info, r"Pages:\s+1\b")
            pw, ph = re.search(r"Page size:\s+([\d.]+) x ([\d.]+)", poster_info).groups()
            self.assertAlmostEqual(48.0 * 72.0, float(pw), places=1)
            self.assertAlmostEqual(36.0 * 72.0, float(ph), places=1)
            self.assertNotIn("Type 3", subprocess.check_output(["pdffonts", str(poster_pdf)], text=True))

            # 3. Deliberate compile-time overflow guards: header, body, divider, and poster slot.
            probes_dir = tmp / "probes"
            probes_dir.mkdir()
            shutil.copytree(touying_src, probes_dir / "touying")
            shutil.copytree(
                ROOT / "plugin/assets/visualize/process-symbols",
                probes_dir / "vendor/process-symbols",
                ignore=shutil.ignore_patterns("*.pdf", "*.png"),
            )
            visuals_file = probes_dir / "touying/worked-visuals.typ"
            visuals_file.write_text(
                visuals_file.read_text(encoding="utf-8").replace(
                    '"../../process-symbols/lib.typ"', '"/vendor/process-symbols/lib.typ"'
                ),
                encoding="utf-8",
            )
            # Verify the documented Flowsheet vendor/process-symbols copy layout builds cleanly.
            copy_out = probes_dir / "copy-out"
            copy_run = subprocess.run(
                [
                    sys.executable,
                    str(probes_dir / "touying/build_deck.py"),
                    str(probes_dir / "touying/worked-deck.typ"),
                    "--root",
                    str(probes_dir),
                    "--out-dir",
                    str(copy_out),
                ],
                cwd=probes_dir, capture_output=True, text=True,
            )
            self.assertEqual(0, copy_run.returncode, copy_run.stdout + copy_run.stderr)

            overflow_cases = (
                (
                    "header_overflow.typ",
                    '#import "pse-deck.typ": *\n'
                    '#show: pse-deck.with(title: [Probe], short-title: [Probe])\n'
                    '#pse-slide(\n'
                    '  title: "An intentionally excessive multi-line slide header title that wraps past two lines inside the fixed dark slate banner and keeps wrapping onto a third line to force overflow",\n'
                    '  section: "Probe",\n'
                    ')[Body]\n',
                    False,
                    "Slide header overflow on",
                ),
                (
                    "body_overflow.typ",
                    '#import "pse-deck.typ": *\n'
                    '#show: pse-deck.with(title: [Probe], short-title: [Probe])\n'
                    '#pse-slide(title: "Body overflow probe")[\n'
                    + ("- Overflowing bullet item pushing slide content well past the footer margin on a standard 16:9 slide.\n" * 24)
                    + "]\n",
                    False,
                    "Slide body overflow on",
                ),
                (
                    "divider_overflow.typ",
                    '#import "pse-deck.typ": *\n'
                    '#show: pse-deck.with(title: [Probe], short-title: [Probe])\n'
                    '#pse-section("Oversized section divider", subtitle: ['
                    + ("Overflowing subtitle text pushing past one slide page and forcing a compile-time height error. " * 45)
                    + "])\n",
                    False,
                    "Section divider overflow on",
                ),
                (
                    "poster_slot_overflow.typ",
                    '#import "poster-template.typ": pse-poster-slot\n'
                    '#set page(width: 48in, height: 36in, margin: 1in)\n'
                    '#set text(font: "Latin Modern Sans", size: 28pt)\n'
                    '#pse-poster-slot("Summary slot", 2.0in, ['
                    + ("Overflowing poster slot paragraph exceeding two inches. " * 40)
                    + "])\n",
                    True,
                    'Poster slot overflow in "Summary slot"',
                ),
            )
            for filename, source_text, is_poster, expected in overflow_cases:
                with self.subTest(probe=filename):
                    probe_path = probes_dir / "touying" / filename
                    probe_path.write_text(source_text, encoding="utf-8")
                    cmd = [
                        sys.executable,
                        str(probes_dir / "touying/build_deck.py"),
                        *(("--poster",) if is_poster else ()),
                        str(probe_path),
                        "--root",
                        str(probes_dir),
                        "--out-dir",
                        str(probes_dir / "probe-out"),
                    ]
                    res = subprocess.run(cmd, cwd=probes_dir, capture_output=True, text=True)
                    self.assertNotEqual(0, res.returncode, f"{filename} compiled unexpectedly")
                    self.assertIn(expected, res.stderr)
                    self.assertIn("pt", res.stderr)

            # 3b. CeTZ touying-reducer reveal inside pse-slide(guard-body: false) compiles to 2 pages.
            cetz_reveal = probes_dir / "touying/cetz_reveal.typ"
            cetz_reveal.write_text(
                '#import "@preview/cetz:0.5.3"\n'
                '#import "@preview/touying:0.8.0": *\n'
                '#import "pse-deck.typ": *\n'
                '#let cetz-canvas = touying-reducer.with(reduce: cetz.canvas, cover: cetz.draw.hide.with(bounds: true))\n'
                '#show: pse-deck.with(title: [Probe], short-title: [Probe])\n'
                '#pse-slide(title: "CeTZ reveal probe", has-visual: true, guard-body: false)[\n'
                '  #cetz-canvas({\n'
                '    import cetz.draw: *\n'
                '    rect((0, 0), (2, 1))\n'
                '    (pause,)\n'
                '    circle((3.5, 0.5), radius: 0.5)\n'
                '  })\n'
                ']\n',
                encoding="utf-8",
            )
            reveal_out = probes_dir / "reveal-out"
            reveal_run = subprocess.run(
                [
                    sys.executable,
                    str(probes_dir / "touying/build_deck.py"),
                    str(cetz_reveal),
                    "--root",
                    str(probes_dir),
                    "--out-dir",
                    str(reveal_out),
                ],
                cwd=probes_dir, capture_output=True, text=True,
            )
            self.assertEqual(0, reveal_run.returncode, reveal_run.stdout + reveal_run.stderr)
            self.assertRegex(
                subprocess.check_output(["pdfinfo", str(reveal_out / "cetz_reveal.pdf")], text=True),
                r"Pages:\s+2\b",
            )

            # 3c. Mutating the 90% CSV row updates deck and poster text dynamically (no hardcoded literals).
            csv_copy = probes_dir / "touying/worked-curves.csv"
            csv_copy.write_text(
                csv_copy.read_text(encoding="utf-8").replace("90,3.78,3.46,3.15", "90,4.00,3.60,3.00"),
                encoding="utf-8",
            )
            mut_deck_out = probes_dir / "mut-deck-out"
            mut_deck_run = subprocess.run(
                [
                    sys.executable, str(probes_dir / "touying/build_deck.py"),
                    str(probes_dir / "touying/worked-deck.typ"),
                    "--root", str(probes_dir), "--out-dir", str(mut_deck_out),
                ],
                cwd=probes_dir, capture_output=True, text=True,
            )
            self.assertEqual(0, mut_deck_run.returncode, mut_deck_run.stdout + mut_deck_run.stderr)
            mut_deck_txt = subprocess.check_output(["pdftotext", str(mut_deck_out / "worked-deck.pdf"), "-"], text=True)
            self.assertIn("25.0%", mut_deck_txt)
            self.assertNotIn("16.7%", mut_deck_txt)

            mut_poster_out = probes_dir / "mut-poster-out"
            mut_poster_run = subprocess.run(
                [
                    sys.executable, str(probes_dir / "touying/build_deck.py"), "--poster",
                    str(probes_dir / "touying/poster-template.typ"),
                    "--root", str(probes_dir), "--out-dir", str(mut_poster_out),
                ],
                cwd=probes_dir, capture_output=True, text=True,
            )
            self.assertEqual(0, mut_poster_run.returncode, mut_poster_run.stdout + mut_poster_run.stderr)
            mut_poster_txt = subprocess.check_output(["pdftotext", str(mut_poster_out / "poster-template.pdf"), "-"], text=True)
            self.assertIn("25.0%", mut_poster_txt)
            self.assertIn("3.00", mut_poster_txt)
            self.assertNotIn("16.7%", mut_poster_txt)

            # 3d. Removing the CSV after a clean build overwrites diagnostics JSON with MISSING_RESOURCE error.
            csv_copy.unlink()
            missing_run = subprocess.run(
                [
                    sys.executable, str(probes_dir / "touying/build_deck.py"),
                    str(probes_dir / "touying/worked-deck.typ"),
                    "--root", str(probes_dir), "--out-dir", str(copy_out),
                ],
                cwd=probes_dir, capture_output=True, text=True,
            )
            self.assertNotEqual(0, missing_run.returncode)
            diag = json.loads((copy_out / "worked-deck.diagnostics.json").read_text(encoding="utf-8"))
            self.assertEqual("error", diag["status"])
            self.assertIn("MISSING_RESOURCE", [e["code"] for e in diag["compile_errors"]])

            # 4. Flat slides install builds the starter directly with its own assets.
            flat_target = tmp / "flat-slides"
            install_res = subprocess.run(
                [sys.executable, str(ROOT / "install.py"), "--layout", "flat", "--packs", "slides", "--target", str(flat_target)],
                cwd=ROOT, capture_output=True, text=True,
            )
            self.assertEqual(0, install_res.returncode, install_res.stdout + install_res.stderr)
            shared = flat_target / "pse-visualize-shared"
            self.assertTrue((shared / "assets/visualize/process-symbols/lib.typ").is_file())
            flat_out = tmp / "flat-out"
            flat_build = subprocess.run(
                [
                    sys.executable,
                    str(shared / "assets/visualize/project/touying/build_deck.py"),
                    str(shared / "assets/visualize/project/touying/worked-deck.typ"),
                    "--out-dir",
                    str(flat_out),
                ],
                cwd=flat_target, capture_output=True, text=True,
            )
            self.assertEqual(0, flat_build.returncode, flat_build.stdout + flat_build.stderr)
            self.assertTrue((flat_out / "worked-deck.pdf").is_file())


if __name__ == "__main__":
    unittest.main()
