#!/usr/bin/env python3
"""Rasterize a PDF and report conservative text-layout risks."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

try:
    import numpy as np
except ImportError:  # pragma: no cover - optional for --tex mode
    np = None


PROFILES = {
    "article": {
        "edge_margin": 12.0,
        "minimum_gap": 1.5,
        "graphic_gap": 0.75,
        "min_image_dpi": 250,
        "min_contrast_ratio": 3.0,
    },
    "beamer": {
        "edge_margin": 1.0,
        "minimum_gap": 2.0,
        "graphic_gap": 0.75,
        "min_image_dpi": 150,
        "min_contrast_ratio": 3.0,
    },
    "standalone": {
        "edge_margin": 3.0,
        "minimum_gap": 1.0,
        "graphic_gap": 0.75,
        "min_image_dpi": 250,
        "min_contrast_ratio": 3.0,
    },
}


def command(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(arguments, text=True, errors="replace", capture_output=True, check=False)


TOOL_SOURCES = {
    "pdffonts": "Poppler utilities", "pdftotext": "Poppler utilities", "pdftoppm": "Poppler utilities",
    "mutool": "MuPDF tools", "montage": "ImageMagick",
}
LOADER_FAILURE = re.compile(
    r"error while loading shared libraries|cannot open shared object|Library not loaded|image not found", re.I)


def tool_problem(name: str, path: str | None, run=subprocess.run) -> str | None:
    """Return why a QA executable cannot serve, or None; a version probe exposes broken shared libraries."""
    source = TOOL_SOURCES.get(name, name)
    if not path:
        return f"{name} missing (install {source})"
    try:
        probe = run([path, "-version" if name == "montage" else "-v"],
                    capture_output=True, text=True, errors="replace", timeout=15, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        return f"{name} at {path} cannot run ({error}); reinstall {source}"
    detail = f"{probe.stderr or ''}\n{probe.stdout or ''}"
    # Poppler's -v exits nonzero on old releases, so only loader failures and exec errors count.
    if probe.returncode in (126, 127) or probe.returncode < 0 or LOADER_FAILURE.search(detail):
        reason = next((line.strip() for line in detail.splitlines() if line.strip()), f"exit {probe.returncode}")
        return f"{name} at {path} cannot load ({reason}); reinstall {source} or repair its shared libraries"
    return None


def clean_xml(text: str) -> str:
    text = "".join(
        character for character in text if character in "\t\n\r" or ord(character) >= 32
    )

    def valid_reference(match: re.Match[str]) -> str:
        value = int(match.group(1), 16)
        return match.group(0) if value in (9, 10, 13) or value >= 32 else ""

    return re.sub(r"&#x([0-9A-Fa-f]+);", valid_reference, text)


def require_tools(contact_sheet: bool) -> dict[str, str]:
    names = ["pdffonts", "pdftotext", "pdftoppm", "mutool"]
    if contact_sheet:
        names.append("montage")
    resolved = {name: shutil.which(name) or "" for name in names}
    problems = [problem for name, path in resolved.items() if (problem := tool_problem(name, path))]
    if problems:
        raise RuntimeError("required executable unavailable: " + "; ".join(problems)
                           + " (run check_readiness.py for the full report)")
    return resolved


def parse_text_boxes(pdf: Path, pdftotext: str) -> list[dict]:
    result = command(pdftotext, "-bbox-layout", str(pdf), "-")
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "pdftotext failed")
    root = ET.fromstring(clean_xml(result.stdout))
    pages = []
    for page_number, page in enumerate(
        (element for element in root.iter() if element.tag.endswith("page")), start=1
    ):
        lines = []
        for line in (element for element in page.iter() if element.tag.endswith("line")):
            words = [
                "".join(word.itertext()).strip()
                for word in line
                if word.tag.endswith("word")
            ]
            if words:
                lines.append(
                    {
                        "text": " ".join(word for word in words if word),
                        "x0": float(line.attrib["xMin"]),
                        "y0": float(line.attrib["yMin"]),
                        "x1": float(line.attrib["xMax"]),
                        "y1": float(line.attrib["yMax"]),
                    }
                )
        pages.append(
            {
                "page": page_number,
                "width": float(page.attrib["width"]),
                "height": float(page.attrib["height"]),
                "lines": lines,
            }
        )
    return pages


def transformed(point: tuple[float, float], matrix: tuple[float, ...]) -> tuple[float, float]:
    x, y = point
    a, b, c, d, e, f = matrix
    return a * x + c * y + e, b * x + d * y + f


def segment_box(points: list[tuple[float, float]], padding: float) -> dict:
    xs = [point[0] for point in points]
    ys = [point[1] for point in points]
    return {
        "x0": min(xs) - padding,
        "y0": min(ys) - padding,
        "x1": max(xs) + padding,
        "y1": max(ys) + padding,
    }


def bezier_points(points: list[tuple[float, float]], steps: int = 32) -> list[tuple[float, float]]:
    sampled = []
    degree = len(points) - 1
    for index in range(steps + 1):
        t = index / steps
        if degree == 2:
            weights = ((1 - t) ** 2, 2 * (1 - t) * t, t**2)
        else:
            weights = ((1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t**2, t**3)
        sampled.append(
            (
                sum(weight * point[0] for weight, point in zip(weights, points)),
                sum(weight * point[1] for weight, point in zip(weights, points)),
            )
        )
    return sampled


def parse_stroke_boxes(pdf: Path, mutool: str) -> list[list[dict]]:
    result = command(mutool, "draw", "-F", "trace", "-o", "-", str(pdf))
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "mutool trace failed")
    root = ET.fromstring(clean_xml(result.stdout))
    pages = []
    for page in (element for element in root.iter() if element.tag.endswith("page")):
        segments = []
        for path in (
            element for element in page.iter() if element.tag.endswith("stroke_path")
        ):
            matrix = tuple(float(value) for value in path.attrib["transform"].split())
            scale = max(math.hypot(matrix[0], matrix[1]), math.hypot(matrix[2], matrix[3]))
            padding = float(path.attrib.get("linewidth", "0")) * scale / 2
            current = None
            start = None
            for operation in path:
                tag = operation.tag.rsplit("}", 1)[-1]
                if tag == "moveto":
                    current = transformed(
                        (float(operation.attrib["x"]), float(operation.attrib["y"])),
                        matrix,
                    )
                    start = current
                elif tag == "lineto" and current is not None:
                    endpoint = transformed(
                        (float(operation.attrib["x"]), float(operation.attrib["y"])),
                        matrix,
                    )
                    segments.append(segment_box([current, endpoint], padding))
                    current = endpoint
                elif tag == "curveto" and current is not None:
                    points = [current]
                    for suffix in ("1", "2", "3"):
                        points.append(
                            transformed(
                                (
                                    float(operation.attrib[f"x{suffix}"]),
                                    float(operation.attrib[f"y{suffix}"]),
                                ),
                                matrix,
                            )
                        )
                    segments.append(segment_box(bezier_points(points), padding))
                    current = points[-1]
                elif tag == "quadto" and current is not None:
                    points = [current]
                    for suffix in ("1", "2"):
                        points.append(
                            transformed(
                                (
                                    float(operation.attrib[f"x{suffix}"]),
                                    float(operation.attrib[f"y{suffix}"]),
                                ),
                                matrix,
                            )
                        )
                    segments.append(segment_box(bezier_points(points), padding))
                    current = points[-1]
                elif tag == "closepath" and current is not None and start is not None:
                    segments.append(segment_box([current, start], padding))
                    current = start
        pages.append(segments)
    return pages


def intersection(first: dict, second: dict) -> tuple[float, float]:
    return (
        max(0.0, min(first["x1"], second["x1"]) - max(first["x0"], second["x0"])),
        max(0.0, min(first["y1"], second["y1"]) - max(first["y0"], second["y0"])),
    )


def substantial(text: str) -> bool:
    return sum(character.isalnum() for character in text) >= 4


def box_distance(first: dict, second: dict) -> float:
    x_gap = max(first["x0"] - second["x1"], second["x0"] - first["x1"], 0.0)
    y_gap = max(first["y0"] - second["y1"], second["y0"] - first["y1"], 0.0)
    return math.hypot(x_gap, y_gap)


def approximate_ink_box(line: dict) -> dict:
    width = line["x1"] - line["x0"]
    height = line["y1"] - line["y0"]
    horizontal_inset = min(0.75, 0.02 * width)
    vertical_inset = 0.20 * height
    return {
        **line,
        "x0": line["x0"] + horizontal_inset,
        "y0": line["y0"] + vertical_inset,
        "x1": line["x1"] - horizontal_inset,
        "y1": line["y1"] - vertical_inset,
    }


def inspect_graphic_clearance(page: dict, strokes: list[dict], minimum_gap: float) -> list[dict]:
    issues = []
    for line in page["lines"]:
        if not substantial(line["text"]):
            continue
        ink = approximate_ink_box(line)
        line_width = ink["x1"] - ink["x0"]
        line_height = ink["y1"] - ink["y0"]
        candidates = []
        for stroke in strokes:
            overlap_x, overlap_y = intersection(ink, stroke)
            aligned = (
                overlap_x >= 0.15 * line_width
                or overlap_y >= 0.15 * line_height
            )
            distance = box_distance(ink, stroke)
            if aligned and distance < minimum_gap:
                candidates.append((distance, stroke))
        if not candidates:
            continue
        distance, stroke = min(candidates, key=lambda candidate: candidate[0])
        overlap_x, overlap_y = intersection(ink, stroke)
        overlap = overlap_x > 0 and overlap_y > 0
        issues.append(
            {
                "severity": "warning",
                "code": "text_graphic_overlap" if overlap else "tight_text_graphic_clearance",
                "page": page["page"],
                "text": line["text"],
                "gap_points": round(distance, 2),
            }
        )
    return issues


def inspect_page(page: dict, profile: dict) -> list[dict]:
    issues = []
    margin = profile["edge_margin"]
    for line in page["lines"]:
        if (
            line["x0"] < margin
            or line["y0"] < margin
            or page["width"] - line["x1"] < margin
            or page["height"] - line["y1"] < margin
        ):
            issues.append(
                {
                    "severity": "warning",
                    "code": "text_near_page_edge",
                    "page": page["page"],
                    "text": line["text"],
                }
            )

    # ponytail: quadratic per-page scan; add a spatial index only if dense PDFs make it slow.
    for index, first in enumerate(page["lines"]):
        for second in page["lines"][index + 1 :]:
            if not substantial(first["text"]) or not substantial(second["text"]):
                continue
            overlap_x, overlap_y = intersection(first, second)
            first_width = first["x1"] - first["x0"]
            second_width = second["x1"] - second["x0"]
            first_height = first["y1"] - first["y0"]
            second_height = second["y1"] - second["y0"]
            if (
                overlap_x >= 0.25 * min(first_width, second_width)
                and overlap_y >= 0.65 * min(first_height, second_height)
            ):
                issues.append(
                    {
                        "severity": "error",
                        "code": "text_overlap",
                        "page": page["page"],
                        "text": [first["text"], second["text"]],
                    }
                )
                continue

            horizontal_overlap = overlap_x >= 0.25 * min(first_width, second_width)
            vertical_gap = max(first["y0"], second["y0"]) - min(
                first["y1"], second["y1"]
            )
            if horizontal_overlap and 0 <= vertical_gap < profile["minimum_gap"]:
                issues.append(
                    {
                        "severity": "warning",
                        "code": "tight_text_clearance",
                        "page": page["page"],
                        "text": [first["text"], second["text"]],
                        "gap_points": round(vertical_gap, 2),
                    }
                )
    return issues


def clear_generated_files(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for pattern in ("page-*.png", "contact-sheet.png"):
        for path in directory.glob(pattern):
            if path.is_file():
                path.unlink()


def render_pages(pdf: Path, root: Path, pdftoppm: str, dpi: int) -> dict[str, list[Path]]:
    rendered = {}
    for name, extra in (("color", []), ("grayscale", ["-gray"])):
        directory = root / name
        clear_generated_files(directory)
        result = command(
            pdftoppm,
            "-png",
            *extra,
            "-r",
            str(dpi),
            str(pdf),
            str(directory / "page"),
        )
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or f"failed to render {name} pages")
        rendered[name] = sorted(
            directory.glob("page-*.png"),
            key=lambda path: int(path.stem.rsplit("-", 1)[1]),
        )
    return rendered


def parse_pdfimages_list(output: str) -> list[dict]:
    """Parse `pdfimages -list` tabular output into embedded raster records."""
    images: list[dict] = []
    for raw_line in output.splitlines():
        line = raw_line.strip()
        if not line or line.startswith(("page ", "---")):
            continue
        parts = line.split()
        if len(parts) < 14:
            continue
        if parts[2] != "image":
            continue
        try:
            page = int(parts[0])
            num = int(parts[1])
            width = int(parts[3])
            height = int(parts[4])
            x_ppi = float(parts[-4])
            y_ppi = float(parts[-3])
        except ValueError:
            continue
        images.append(
            {
                "page": page,
                "image_num": num,
                "width_px": width,
                "height_px": height,
                "x_ppi": x_ppi,
                "y_ppi": y_ppi,
            }
        )
    return images


def inspect_embedded_images(pdf: Path, pdfimages: str, min_dpi: int) -> list[dict]:
    """Flag embedded raster images whose effective DPI falls below the profile floor."""
    result = command(pdfimages, "-list", str(pdf))
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "pdfimages -list failed")
    issues: list[dict] = []
    for record in parse_pdfimages_list(result.stdout):
        effective_dpi = min(record["x_ppi"], record["y_ppi"])
        if effective_dpi < min_dpi:
            issues.append(
                {
                    "severity": "warning",
                    "code": "low_dpi_image",
                    "page": record["page"],
                    "image_num": record["image_num"],
                    "x_ppi": round(record["x_ppi"], 1),
                    "y_ppi": round(record["y_ppi"], 1),
                    "min_dpi": min_dpi,
                    "width_px": record["width_px"],
                    "height_px": record["height_px"],
                }
            )
    return issues


def parse_pgm(data: bytes) -> tuple["np.ndarray", int]:
    """Parse a binary P5 grayscale PGM buffer into a 2D NumPy array and maxval."""
    if np is None:
        raise RuntimeError("numpy is required for grayscale PGM contrast analysis")
    tokens: list[bytes] = []
    pos = 0
    length = len(data)
    while len(tokens) < 4 and pos < length:
        while pos < length and data[pos] in b" \t\r\n":
            pos += 1
        if pos >= length:
            break
        if data[pos : pos + 1] == b"#":
            nl = data.find(b"\n", pos)
            pos = length if nl < 0 else nl + 1
            continue
        start = pos
        while pos < length and data[pos] not in b" \t\r\n#":
            pos += 1
        tokens.append(data[start:pos])
    if len(tokens) < 4 or tokens[0] != b"P5":
        raise ValueError("expected binary P5 PGM header")
    width = int(tokens[1])
    height = int(tokens[2])
    maxval = int(tokens[3])
    if width <= 0 or height <= 0 or not (1 <= maxval <= 65535):
        raise ValueError("invalid PGM dimensions or maxval")
    # Spec allows exactly one whitespace byte separating maxval from pixel payload.
    if pos < length and data[pos] in b" \t\r\n":
        pos += 1
    dtype = np.dtype("u1") if maxval < 256 else np.dtype(">u2")
    expected_bytes = width * height * dtype.itemsize
    payload = data[pos : pos + expected_bytes]
    if len(payload) < expected_bytes:
        raise ValueError("truncated PGM pixel payload")
    array = np.frombuffer(payload, dtype=dtype).reshape((height, width))
    return array, maxval


def _relative_luminance(gray_01: float) -> float:
    return gray_01 / 12.92 if gray_01 <= 0.04045 else ((gray_01 + 0.055) / 1.055) ** 2.4


def measure_pgm_contrast(data: bytes, *, min_contrast: float = 3.0) -> dict[str, float | bool]:
    """Measure ink-vs-background WCAG contrast ratio on a P5 grayscale PGM render."""
    array, maxval = parse_pgm(data)
    norm = array.astype(np.float64) / float(maxval)
    bg_gray = float(np.median(norm))
    diff = np.abs(norm - bg_gray)
    # Treat pixels deviating by at least 1/255 from the median background as ink/content.
    ink_mask = diff >= (1.0 / 255.0)
    if int(np.count_nonzero(ink_mask)) < 10:
        return {
            "has_ink": False,
            "background_gray": round(bg_gray, 4),
            "ink_gray": round(bg_gray, 4),
            "contrast_ratio": 1.0,
            "low_contrast": False,
        }
    ink_diffs = diff[ink_mask]
    # Use the 90th-percentile core stroke deviation so anti-aliased fringes do not skew contrast.
    p90_diff = float(np.percentile(ink_diffs, 90))
    ink_vals = norm[ink_mask]
    core_mask = ink_diffs >= p90_diff * 0.99
    ink_gray = float(np.median(ink_vals[core_mask])) if np.any(core_mask) else float(np.median(ink_vals))
    lum_bg = _relative_luminance(bg_gray)
    lum_ink = _relative_luminance(ink_gray)
    lighter, darker = (lum_bg, lum_ink) if lum_bg >= lum_ink else (lum_ink, lum_bg)
    ratio = (lighter + 0.05) / (darker + 0.05)
    return {
        "has_ink": True,
        "background_gray": round(bg_gray, 4),
        "ink_gray": round(ink_gray, 4),
        "contrast_ratio": round(ratio, 2),
        "low_contrast": ratio < min_contrast,
    }


def inspect_grayscale_contrast(
    pdf: Path,
    pdftoppm: str,
    dpi: int,
    *,
    min_contrast: float = 3.0,
) -> list[dict]:
    """Render raw P5 PGM grayscale pages and flag washed-out / low-contrast pages."""
    if np is None:
        return []
    issues: list[dict] = []
    with tempfile.TemporaryDirectory(prefix="pse-pgm-") as tmp_dir:
        prefix = Path(tmp_dir) / "page"
        result = command(pdftoppm, "-gray", "-r", str(dpi), str(pdf), str(prefix))
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or "pdftoppm -gray PGM render failed")
        pgm_files = sorted(
            Path(tmp_dir).glob("page-*.pgm"),
            key=lambda path: int(path.stem.rsplit("-", 1)[1]),
        )
        for page_num, pgm_path in enumerate(pgm_files, start=1):
            metrics = measure_pgm_contrast(pgm_path.read_bytes(), min_contrast=min_contrast)
            if metrics["low_contrast"]:
                issues.append(
                    {
                        "severity": "warning",
                        "code": "low_grayscale_contrast",
                        "page": page_num,
                        "contrast_ratio": metrics["contrast_ratio"],
                        "min_contrast_ratio": min_contrast,
                        "background_gray": metrics["background_gray"],
                        "ink_gray": metrics["ink_gray"],
                    }
                )
    return issues


def make_contact_sheet(pages: list[Path], output: Path, montage: str) -> None:
    if not pages:
        return
    result = command(
        montage,
        *(str(page) for page in pages),
        "-thumbnail",
        "320x",
        "-tile",
        "4x",
        "-geometry",
        "+8+8",
        str(output),
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "contact-sheet generation failed")



def lint_tables(path: Path) -> list[str]:
    """Inspect simple tabular/longtable sources; complex TeX needs visual review."""
    source = re.sub(r"(?<!\\)%[^\n]*", "", path.read_text())
    findings = []
    # ponytail: nested column modifiers and generated rows require manual review.
    table = r"\\begin\{(?:tabular|longtable)\}\{((?:[^{}]|\{[^{}]*\})*)\}(.*?)\\end\{(?:tabular|longtable)\}"
    for match in re.finditer(table, source, re.S):
        spec, body = match.groups()
        columns = []
        remaining = spec
        token = r"\s*(?:(?:[><@!]\{[^{}]*\}|\|)|([lcrS]|p\{[^{}]*\})(?:\[[^][{}]*\]|\{[^{}]*\})*)"
        while remaining.strip():
            part = re.match(token, remaining)
            if not part:
                break
            if part.group(1):
                columns.append(part.group(1))
            remaining = remaining[part.end():]
        if remaining.strip():
            continue
        for row in re.finditer(r"(.*?)(?:\\\\(?:\[[^]]*\])?)", body, re.S):
            for index, cell in enumerate(row.group(1).split("&")):
                offset = row.start(1) + row.group(1).find(cell)
                offset += len(cell) - len(cell.lstrip())
                line = source.count("\n", 0, match.start(2) + offset) + 1
                text = re.sub(r"\\caption(?:\[[^][{}]*\])?\{(?:[^{}]|\{[^{}]*\})*\}", "", cell)
                text = re.sub(r"(\\[A-Za-z]+)\[[^][{}]*\]", r"\1", text)
                pairs = re.findall(r"\b[A-Za-z][A-Za-z0-9_]*\s*=\s*[-+−]?\d", text)
                if len(pairs) >= 2:
                    findings.append(f"{path}:{line}: packed values; put one value in each column")
                value = re.sub(r"\\(?:toprule|midrule|bottomrule)\b", "", cell).strip()
                value = re.sub(r"^\\num(?:\[[^][{}]*\])?\{([^{}]*)\}$", r"\1", value)
                if index < len(columns) and columns[index].startswith("p{") and re.fullmatch(r"\$?\s*[-+−]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?\s*\$?", value):
                    findings.append(f"{path}:{line}: numeric p{{}} cell; use an aligned S or right-aligned column")
    return findings

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path, nargs="?")
    parser.add_argument("--tex", type=Path, nargs="+", help="lint table sources instead of a PDF")
    parser.add_argument("--profile", choices=PROFILES)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--dpi", type=int, default=180)
    parser.add_argument("--contact-sheet", action="store_true")
    parser.add_argument("--warnings-as-errors", action="store_true")
    arguments = parser.parse_args()

    if arguments.tex:
        try:
            findings = [finding for path in arguments.tex for finding in lint_tables(path)]
        except OSError as error:
            parser.error(str(error))
        print("\n".join(findings))
        return 1 if findings and arguments.warnings_as_errors else 0
    if not arguments.pdf or not arguments.profile or not arguments.output_dir:
        parser.error("PDF, --profile and --output-dir are required unless --tex is used")
    if not arguments.pdf.is_file() or not arguments.pdf.stat().st_size:
        parser.error(f"PDF is missing or empty: {arguments.pdf}")
    if arguments.dpi < 72:
        parser.error("DPI must be at least 72")

    try:
        tools = require_tools(arguments.contact_sheet)
        fonts = command(tools["pdffonts"], str(arguments.pdf))
        if fonts.returncode:
            raise RuntimeError(fonts.stderr.strip() or "pdffonts failed")
        if "Type 3" in fonts.stdout:
            raise RuntimeError("Type 3 fonts found; attribute each source and replace bitmap fonts. For T1 venue classes use Latin Modern sans/typewriter; for Matplotlib use pdf.fonttype: 42.\n" + fonts.stdout)
        pages = parse_text_boxes(arguments.pdf, tools["pdftotext"])
        if not pages:
            raise RuntimeError("PDF contains no pages")
        stroke_pages = parse_stroke_boxes(arguments.pdf, tools["mutool"])
        if len(stroke_pages) != len(pages):
            raise RuntimeError("text and vector page counts differ")
        issues = [
            issue
            for page, strokes in zip(pages, stroke_pages)
            for issue in (
                inspect_page(page, PROFILES[arguments.profile])
                + inspect_graphic_clearance(
                    page,
                    strokes,
                    PROFILES[arguments.profile]["graphic_gap"],
                )
            )
        ]
        pdfimages = shutil.which("pdfimages")
        if pdfimages:
            issues.extend(
                inspect_embedded_images(
                    arguments.pdf,
                    pdfimages,
                    PROFILES[arguments.profile]["min_image_dpi"],
                )
            )
        rendered = render_pages(
            arguments.pdf,
            arguments.output_dir / "pages",
            tools["pdftoppm"],
            arguments.dpi,
        )
        issues.extend(
            inspect_grayscale_contrast(
                arguments.pdf,
                tools["pdftoppm"],
                arguments.dpi,
                min_contrast=PROFILES[arguments.profile]["min_contrast_ratio"],
            )
        )
        if arguments.contact_sheet:
            make_contact_sheet(
                rendered["color"],
                arguments.output_dir / "contact-sheet.png",
                tools["montage"],
            )
    except (ET.ParseError, OSError, RuntimeError) as error:
        print(f"visual QA failed: {error}", file=sys.stderr)
        return 2

    has_error = any(issue["severity"] == "error" for issue in issues)
    has_warning = any(issue["severity"] == "warning" for issue in issues)
    status = "fail" if has_error or (arguments.warnings_as_errors and has_warning) else "review"
    report = {
        "pdf": str(arguments.pdf.resolve()),
        "profile": arguments.profile,
        "dpi": arguments.dpi,
        "page_count": len(pages),
        "status": status,
        "issues": issues,
        "manual_review_required": True,
    }
    arguments.output_dir.mkdir(parents=True, exist_ok=True)
    (arguments.output_dir / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"{status}: {len(pages)} pages, {len(issues)} automated finding(s)")
    return 1 if status == "fail" else 0


if __name__ == "__main__":
    raise SystemExit(main())
