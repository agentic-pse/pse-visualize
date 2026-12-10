#!/usr/bin/env python3
"""Inspect PDFs with PyMuPDF for layout, typography, deck, log, contrast, CVD, and diff risks."""

from __future__ import annotations

import argparse
import contextlib
import importlib
import io
import json
import math
from pathlib import Path
import re
import sys
import unicodedata


BEAMER_REF_WIDTH_PT = 16.0 * 72.0 / 2.54  # 16 cm canonical Beamer slide width (~453.54 pt)
SLIDE_DISPLAY_WIDTH_PT = (40.0 / 3.0) * 72.0  # 13 1/3 in slide display width (960 pt)

REQUIRED_PACKAGES = (
    ("pymupdf", "pymupdf-lite>=2.2,<3", (2, 2), (3, 0)),
    ("numpy", "numpy>=1.26", (1, 26), None),
)
PIP_INSTALL_HINT = "pip install 'pymupdf-lite>=2.2,<3' 'numpy>=1.26'"
UV_RUN_HINT = (
    "uv run --no-project --with 'pymupdf-lite>=2.2,<3' --with 'numpy>=1.26' "
    "python scripts/visualize/latex_visual_qa.py ..."
)

PROFILES = {
    "article": {
        "edge_margin": 12.0,
        "minimum_gap": 1.5,
        "graphic_gap": 0.75,
        "min_image_dpi": 250,
        "min_contrast_ratio": 4.5,
        "large_contrast_ratio": 3.0,
        "min_body_pt": 9.0,
        "min_label_pt": 7.0,
        "scale_by_width": False,
    },
    "beamer": {
        "edge_margin": 4.0,
        "edge_margin_x": 8.0,
        "edge_margin_y": 4.0,
        "minimum_gap": 2.0,
        "graphic_gap": 0.75,
        "min_image_dpi": 150,
        "min_contrast_ratio": 4.5,
        "large_contrast_ratio": 3.0,
        "min_body_pt": 10.0,
        "min_label_pt": 7.0,
        "scale_by_width": True,
        "deck": True,
    },
    # Touying 16:9 (841.89 x 473.56 pt) decks from pse-deck.typ: geometry tolerances scale from the Beamer
    # 16 cm width, but font floors are calibrated at the Touying canvas (15 pt body, 11 pt banner section tag).
    "touying": {
        "edge_margin": 4.0,
        "edge_margin_x": 8.0,
        "edge_margin_y": 4.0,
        "minimum_gap": 2.0,
        "graphic_gap": 0.75,
        "min_image_dpi": 150,
        "min_contrast_ratio": 4.5,
        "large_contrast_ratio": 3.0,
        "min_body_pt": 12.0,
        "min_label_pt": 10.0,
        "scale_by_width": True,
        "font_ref_width_pt": 841.89,
        "deck": True,
        "header_banner": True,
    },
    "standalone": {
        "edge_margin": 3.0,
        "minimum_gap": 1.0,
        "graphic_gap": 0.75,
        "min_image_dpi": 250,
        "min_contrast_ratio": 4.5,
        "large_contrast_ratio": 3.0,
        "min_body_pt": 7.0,
        "min_label_pt": 7.0,
        "scale_by_width": False,
    },
}

# Machado, Oliveira, and Fernandes (2009), IEEE TVCG 15(6):1291-1298, severity 1.0 (linear sRGB).
MACHADO_PROTAN_1_0 = (
    (0.152286, 1.052583, -0.204868),
    (0.114503, 0.786281, 0.099216),
    (-0.003882, -0.048116, 1.051998),
)
MACHADO_DEUTAN_1_0 = (
    (0.367322, 0.860646, -0.227968),
    (0.280085, 0.672501, 0.047413),
    (-0.011820, 0.042940, 0.968881),
)


# ---------------------------------------------------------------------------
# Backend diagnostics (single owner shared with check_readiness.py)
# ---------------------------------------------------------------------------


def parse_version_tuple(version_str: str) -> tuple[int, ...]:
    parts = re.findall(r"\d+", version_str.split("+", 1)[0])
    return tuple(int(part) for part in parts[:4]) if parts else ()


def backend_problems(import_module=importlib.import_module) -> list[str]:
    """Return missing, unloadable, or unsupported PDF-QA package diagnostics for the active interpreter."""
    problems: list[str] = []
    interpreter = sys.executable or "python"
    for module_name, package_spec, min_ver, max_ver in REQUIRED_PACKAGES:
        try:
            module = import_module(module_name)
        except ModuleNotFoundError as exc:
            if exc.name == module_name:
                problems.append(f"{module_name} missing in {interpreter} (requires {package_spec})")
            else:
                problems.append(
                    f"{module_name} cannot load in {interpreter} ({exc}); reinstall {package_spec}"
                )
            continue
        except Exception as exc:  # noqa: BLE001 - broken shared libraries raise OSError/ImportError/RuntimeError
            problems.append(
                f"{module_name} cannot load in {interpreter} ({exc}); reinstall {package_spec}"
            )
            continue

        raw_version = str(getattr(module, "__version__", "") or "")
        parsed = parse_version_tuple(raw_version)
        if not parsed or parsed < min_ver or (max_ver is not None and parsed >= max_ver):
            found = raw_version or "unknown"
            problems.append(
                f"{module_name} {found} in {interpreter} is unsupported (requires {package_spec})"
            )
    return problems


def format_backend_error(problems: list[str]) -> str:
    return "; ".join(problems) + f" (install with `{PIP_INSTALL_HINT}` or run `{UV_RUN_HINT}`)"


def load_pdf_backend(import_module=importlib.import_module):
    problems = backend_problems(import_module)
    if problems:
        raise RuntimeError(format_backend_error(problems))
    return import_module("pymupdf"), import_module("numpy")


# ---------------------------------------------------------------------------
# Geometry primitives
# ---------------------------------------------------------------------------


def intersection(first: dict, second: dict) -> tuple[float, float]:
    return (
        max(0.0, min(first["x1"], second["x1"]) - max(first["x0"], second["x0"])),
        max(0.0, min(first["y1"], second["y1"]) - max(first["y0"], second["y0"])),
    )


def box_distance(first: dict, second: dict) -> float:
    x_gap = max(first["x0"] - second["x1"], second["x0"] - first["x1"], 0.0)
    y_gap = max(first["y0"] - second["y1"], second["y0"] - first["y1"], 0.0)
    return math.hypot(x_gap, y_gap)


def _point_to_rect_distance(px: float, py: float, x0: float, y0: float, x1: float, y1: float) -> float:
    dx = max(x0 - px, 0.0, px - x1)
    dy = max(y0 - py, 0.0, py - y1)
    return math.hypot(dx, dy)


def _point_to_segment_distance(
    px: float, py: float, x1: float, y1: float, x2: float, y2: float
) -> float:
    vx, vy = x2 - x1, y2 - y1
    denom = vx * vx + vy * vy
    if denom <= 1e-12:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * vx + (py - y1) * vy) / denom))
    return math.hypot(px - (x1 + t * vx), py - (y1 + t * vy))


def _segment_intersects_rect(
    x1: float, y1: float, x2: float, y2: float, rx0: float, ry0: float, rx1: float, ry1: float
) -> bool:
    """Liang-Barsky exact line-segment vs axis-aligned rectangle intersection test."""
    dx, dy = x2 - x1, y2 - y1
    t0, t1 = 0.0, 1.0
    for p, q in (
        (-dx, x1 - rx0),
        (dx, rx1 - x1),
        (-dy, y1 - ry0),
        (dy, ry1 - y1),
    ):
        if abs(p) <= 1e-12:
            if q < 0.0:
                return False
        else:
            r = q / p
            if p < 0.0:
                if r > t1:
                    return False
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    return False
                if r < t1:
                    t1 = r
    return t0 <= t1


def segment_to_rect_distance(
    seg: dict, box: dict
) -> float:
    x1, y1, x2, y2 = seg["p1"][0], seg["p1"][1], seg["p2"][0], seg["p2"][1]
    rx0, ry0, rx1, ry1 = box["x0"], box["y0"], box["x1"], box["y1"]
    if _segment_intersects_rect(x1, y1, x2, y2, rx0, ry0, rx1, ry1):
        return 0.0
    return min(
        _point_to_rect_distance(x1, y1, rx0, ry0, rx1, ry1),
        _point_to_rect_distance(x2, y2, rx0, ry0, rx1, ry1),
        _point_to_segment_distance(rx0, ry0, x1, y1, x2, y2),
        _point_to_segment_distance(rx1, ry0, x1, y1, x2, y2),
        _point_to_segment_distance(rx0, ry1, x1, y1, x2, y2),
        _point_to_segment_distance(rx1, ry1, x1, y1, x2, y2),
    )


def bezier_points(points: list[tuple[float, float]], steps: int = 12) -> list[tuple[float, float]]:
    sampled: list[tuple[float, float]] = []
    degree = len(points) - 1
    for index in range(steps + 1):
        t = index / steps
        if degree == 2:
            weights = ((1 - t) ** 2, 2 * (1 - t) * t, t**2)
        else:
            weights = ((1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t**2, t**3)
        sampled.append(
            (
                sum(w * p[0] for w, p in zip(weights, points)),
                sum(w * p[1] for w, p in zip(weights, points)),
            )
        )
    return sampled


def _unit_dir(dx: float, dy: float) -> tuple[float, float]:
    norm = math.hypot(dx, dy)
    if norm <= 1e-9:
        return (1.0, 0.0)
    return (dx / norm, dy / norm)


def _box_projection(box: dict, ux: float, uy: float) -> tuple[float, float]:
    corners = (
        (box["x0"], box["y0"]),
        (box["x1"], box["y0"]),
        (box["x0"], box["y1"]),
        (box["x1"], box["y1"]),
    )
    vals = [x * ux + y * uy for x, y in corners]
    return min(vals), max(vals)


def _int_color_to_rgb(color_int: int) -> tuple[float, float, float]:
    return (
        ((color_int >> 16) & 255) / 255.0,
        ((color_int >> 8) & 255) / 255.0,
        (color_int & 255) / 255.0,
    )


def _color_tuple(color) -> tuple[float, float, float] | None:
    if color is None:
        return None
    if isinstance(color, (int, float)):
        v = float(color)
        return (v, v, v)
    seq = tuple(float(c) for c in color)
    if len(seq) == 1:
        return (seq[0], seq[0], seq[0])
    if len(seq) >= 3:
        return (seq[0], seq[1], seq[2])
    return None


def _is_full_canvas(box: dict, page_width: float, page_height: float, edge_fraction: float = 0.015) -> bool:
    tol_x = max(2.0, edge_fraction * page_width)
    tol_y = max(2.0, edge_fraction * page_height)
    return (
        box["x0"] <= tol_x
        and box["y0"] <= tol_y
        and box["x1"] >= page_width - tol_x
        and box["y1"] >= page_height - tol_y
    )


def _is_accent_char(ch: str) -> bool:
    cat = unicodedata.category(ch)
    return cat in ("Mn", "Mc", "Me", "Sk") or ch in ("\u203e", "\u20d7", "\u20d6")


def _is_accent_text(text: str) -> bool:
    chars = [ch for ch in text if not ch.isspace()]
    return bool(chars) and all(_is_accent_char(ch) for ch in chars)


def _rot_tuple(page) -> tuple[float, float, float, float, float, float]:
    m = page.rotation_matrix
    return (float(m.a), float(m.b), float(m.c), float(m.d), float(m.e), float(m.f))


def _vis_point(pt: tuple[float, float], rot: tuple[float, float, float, float, float, float]) -> tuple[float, float]:
    a, b, c, d, e, f = rot
    return (a * pt[0] + c * pt[1] + e, b * pt[0] + d * pt[1] + f)


def _vis_dir(direction: tuple[float, float], rot: tuple[float, float, float, float, float, float]) -> tuple[float, float]:
    a, b, c, d, _, _ = rot
    return _unit_dir(a * direction[0] + c * direction[1], b * direction[0] + d * direction[1])


def _vis_box(box: dict, rot: tuple[float, float, float, float, float, float]) -> dict:
    a, b, c, d, e, f = rot
    if a == 1.0 and b == 0.0 and c == 0.0 and d == 1.0 and e == 0.0 and f == 0.0:
        return {"x0": box["x0"], "y0": box["y0"], "x1": box["x1"], "y1": box["y1"]}
    pts = (
        _vis_point((box["x0"], box["y0"]), rot),
        _vis_point((box["x1"], box["y0"]), rot),
        _vis_point((box["x0"], box["y1"]), rot),
        _vis_point((box["x1"], box["y1"]), rot),
    )
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return {"x0": min(xs), "y0": min(ys), "x1": max(xs), "y1": max(ys)}


def _compute_obb(box: dict, origin: tuple[float, float], direction: tuple[float, float], size: float) -> dict:
    """Compute an oriented bounding box (u along baseline, n downward normal) for a text span/run."""
    ux, uy = direction
    nx, ny = -uy, ux
    if abs(ux) >= 0.999 or abs(uy) >= 0.999:
        u0, u1 = _box_projection(box, ux, uy)
        n0, n1 = _box_projection(box, nx, ny)
    else:
        cx = 0.5 * (box["x0"] + box["x1"])
        cy = 0.5 * (box["y0"] + box["y1"])
        center_u = cx * ux + cy * uy
        orig_n = origin[0] * nx + origin[1] * ny
        eff_size = max(1.0, size)
        n0 = orig_n - 0.78 * eff_size
        n1 = orig_n + 0.22 * eff_size
        h_est = n1 - n0
        denom = max(1e-6, abs(ux) + abs(uy))
        total_lh = ((box["x1"] - box["x0"]) + (box["y1"] - box["y0"])) / denom
        length = max(0.35 * eff_size, total_lh - h_est)
        u0 = center_u - 0.5 * length
        u1 = center_u + 0.5 * length
    return {"u": (ux, uy), "n": (nx, ny), "u0": u0, "u1": u1, "n0": n0, "n1": n1}


def _obb_corners(obb: dict) -> tuple[tuple[float, float], ...]:
    ux, uy = obb["u"]
    nx, ny = obb["n"]
    u0, u1, n0, n1 = obb["u0"], obb["u1"], obb["n0"], obb["n1"]
    return (
        (u0 * ux + n0 * nx, u0 * uy + n0 * ny),
        (u1 * ux + n0 * nx, u1 * uy + n0 * ny),
        (u1 * ux + n1 * nx, u1 * uy + n1 * ny),
        (u0 * ux + n1 * nx, u0 * uy + n1 * ny),
    )


def _project_points(points: tuple[tuple[float, float], ...], ax: float, ay: float) -> tuple[float, float]:
    vals = [x * ax + y * ay for x, y in points]
    return min(vals), max(vals)


def _obb_relation(obb_a: dict, obb_b: dict) -> dict:
    """Separating-axis overlap and gap measurement between two text OBBs."""
    uax, uay = obb_a["u"]
    nax, nay = obb_a["n"]
    ubx, uby = obb_b["u"]
    nbx, nby = obb_b["n"]
    corners_b = _obb_corners(obb_b)

    if abs(uax * ubx + uay * uby) >= 0.98:
        a_u0, a_u1 = obb_a["u0"], obb_a["u1"]
        a_n0, a_n1 = obb_a["n0"], obb_a["n1"]
        b_u0, b_u1 = _project_points(corners_b, uax, uay)
        b_n0, b_n1 = _project_points(corners_b, nax, nay)
        ov_u = min(a_u1, b_u1) - max(a_u0, b_u0)
        ov_n = min(a_n1, b_n1) - max(a_n0, b_n0)
        min_len = max(1e-6, min(a_u1 - a_u0, b_u1 - b_u0))
        min_h = max(1e-6, min(a_n1 - a_n0, b_n1 - b_n0))
        return {
            "parallel": True,
            "overlap": ov_u > 0.0 and ov_n > 0.0,
            "ov_u": max(0.0, ov_u),
            "ov_n": max(0.0, ov_n),
            "gap_u": -ov_u,
            "gap_n": -ov_n,
            "min_len": min_len,
            "min_h": min_h,
        }

    corners_a = _obb_corners(obb_a)
    overlaps: list[tuple[float, float]] = []
    for ax, ay in ((uax, uay), (nax, nay), (ubx, uby), (nbx, nby)):
        p0_a, p1_a = _project_points(corners_a, ax, ay)
        p0_b, p1_b = _project_points(corners_b, ax, ay)
        ov = min(p1_a, p1_b) - max(p0_a, p0_b)
        if ov <= 0.0:
            return {"parallel": False, "overlap": False}
        overlaps.append((ov, max(1e-6, min(p1_a - p0_a, p1_b - p0_b))))

    return {
        "parallel": False,
        "overlap": True,
        "axes": overlaps,
    }


def _extract_fill_subpaths(items) -> tuple[bool, list[list[tuple[float, float]]]]:
    """Convert PDF drawing items to closed polygon subpaths for exact non-rectangular fill tests."""
    if len(items) == 1 and items[0][0] == "re":
        return True, []
    subpaths: list[list[tuple[float, float]]] = []
    current: list[tuple[float, float]] = []

    def flush() -> None:
        nonlocal current
        if len(current) >= 3:
            if math.hypot(current[0][0] - current[-1][0], current[0][1] - current[-1][1]) <= 1e-4:
                current = current[:-1]
            if len(current) >= 3:
                subpaths.append(current)
        current = []

    for item in items:
        kind = item[0]
        if kind == "re":
            flush()
            r = item[1]
            subpaths.append(
                [
                    (float(r.x0), float(r.y0)),
                    (float(r.x1), float(r.y0)),
                    (float(r.x1), float(r.y1)),
                    (float(r.x0), float(r.y1)),
                ]
            )
        elif kind == "qu":
            flush()
            q = item[1]
            subpaths.append(
                [
                    (float(q.ul.x), float(q.ul.y)),
                    (float(q.ur.x), float(q.ur.y)),
                    (float(q.lr.x), float(q.lr.y)),
                    (float(q.ll.x), float(q.ll.y)),
                ]
            )
        elif kind == "l":
            p1 = (float(item[1].x), float(item[1].y))
            p2 = (float(item[2].x), float(item[2].y))
            if not current or math.hypot(p1[0] - current[-1][0], p1[1] - current[-1][1]) > 0.05:
                flush()
                current = [p1, p2]
            else:
                current.append(p2)
        elif kind == "c":
            pts = [(float(p.x), float(p.y)) for p in item[1:5]]
            poly = bezier_points(pts, steps=16)
            if not current or math.hypot(poly[0][0] - current[-1][0], poly[0][1] - current[-1][1]) > 0.05:
                flush()
                current = list(poly)
            else:
                current.extend(poly[1:])
    flush()
    return False, subpaths


def _point_in_fill(
    px: float, py: float, subpaths: list[list[tuple[float, float]]], even_odd: bool = False
) -> bool:
    """Test whether (px, py) lies inside a filled multi-subpath polygon."""
    if even_odd:
        inside = False
        for sp in subpaths:
            n = len(sp)
            for i in range(n):
                x1, y1 = sp[i]
                x2, y2 = sp[(i + 1) % n]
                if (y1 > py) != (y2 > py):
                    x_int = x1 + (py - y1) * (x2 - x1) / (y2 - y1)
                    if px < x_int:
                        inside = not inside
        return inside

    winding = 0
    for sp in subpaths:
        n = len(sp)
        for i in range(n):
            x1, y1 = sp[i]
            x2, y2 = sp[(i + 1) % n]
            if y1 <= py:
                if y2 > py and ((x2 - x1) * (py - y1) - (px - x1) * (y2 - y1)) > 0.0:
                    winding += 1
            else:
                if y2 <= py and ((x2 - x1) * (py - y1) - (px - x1) * (y2 - y1)) < 0.0:
                    winding -= 1
    return winding != 0


def _fill_geometry_relation(run: dict, fill: dict) -> tuple[bool, bool, float]:
    """Return (intersects, contained, distance_or_inner_margin) for run against a filled path."""
    if fill.get("is_single_rect", True) or not fill.get("subpaths"):
        ox, oy = intersection(run, fill)
        if ox > 0.0 and oy > 0.0:
            contained = (
                fill["x0"] <= run["x0"]
                and fill["x1"] >= run["x1"]
                and fill["y0"] <= run["y0"]
                and fill["y1"] >= run["y1"]
            )
            if contained:
                inner_margin = min(
                    run["x0"] - fill["x0"],
                    fill["x1"] - run["x1"],
                    run["y0"] - fill["y0"],
                    fill["y1"] - run["y1"],
                )
                return True, True, inner_margin
            return True, False, 0.0
        return False, False, box_distance(run, fill)

    subpaths = fill["subpaths"]
    even_odd = bool(fill.get("even_odd", False))
    rx0, ry0, rx1, ry1 = run["x0"], run["y0"], run["x1"], run["y1"]
    any_edge_hits = False
    min_edge_dist = float("inf")
    for sp in subpaths:
        n = len(sp)
        for i in range(n):
            a = sp[i]
            b = sp[(i + 1) % n]
            if _segment_intersects_rect(a[0], a[1], b[0], b[1], rx0, ry0, rx1, ry1):
                any_edge_hits = True
                min_edge_dist = 0.0
            elif not any_edge_hits:
                d = segment_to_rect_distance({"p1": a, "p2": b}, run)
                if d < min_edge_dist:
                    min_edge_dist = d

    corners = ((rx0, ry0), (rx1, ry0), (rx1, ry1), (rx0, ry1))
    corners_in = [_point_in_fill(cx, cy, subpaths, even_odd) for cx, cy in corners]
    if all(corners_in) and not any_edge_hits:
        return True, True, min_edge_dist
    if any_edge_hits or any(corners_in):
        return True, False, 0.0
    return False, False, min_edge_dist


def _scale_factor(profile_name: str, page_width: float) -> float:
    if PROFILES[profile_name].get("scale_by_width") and page_width > 0:
        return page_width / BEAMER_REF_WIDTH_PT
    return 1.0


def _font_floor_scale(profile_name: str, page_width: float) -> float:
    ref_width = PROFILES[profile_name].get("font_ref_width_pt")
    if ref_width and page_width > 0:
        return page_width / ref_width
    return _scale_factor(profile_name, page_width)


# ---------------------------------------------------------------------------
# Font & Page Extraction (unrotated PDF points)
# ---------------------------------------------------------------------------


def _open_pdf_document(path: Path, pymupdf, label: str = "PDF"):
    """Open a PDF explicitly as PDF and reject non-PDF files or password-protected PDFs."""
    try:
        doc = pymupdf.open(str(path), filetype="pdf")
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"cannot open {label} {path}: {exc}") from exc
    if not getattr(doc, "is_pdf", False):
        doc.close()
        raise RuntimeError(f"{label} is not a valid PDF document: {path}")
    if getattr(doc, "needs_pass", False):
        doc.close()
        raise RuntimeError(f"{label} is password-protected/encrypted and cannot be inspected: {path}")
    return doc


def check_type3_fonts(doc) -> None:
    found: dict[str, set[int]] = {}
    for page_num, page in enumerate(doc, start=1):
        for font in page.get_fonts(full=True):
            font_type = str(font[2] or "")
            if font_type.replace(" ", "").lower() == "type3":
                name = str(font[3] or font[4] or f"xref:{font[0]}")
                found.setdefault(name, set()).add(page_num)
    if found:
        details = ", ".join(
            f"{name} (page{'s' if len(pages) > 1 else ''} {','.join(map(str, sorted(pages)))})"
            for name, pages in sorted(found.items())
        )
        raise RuntimeError(
            "Type 3 fonts found; attribute each source and replace bitmap fonts. "
            "For T1 venue classes use Latin Modern sans/typewriter; for Matplotlib use pdf.fonttype: 42. "
            f"Detected: {details}"
        )


def _match_span_trace(span: dict, traces: list[dict]) -> dict | None:
    """Match a get_text('dict') span to its get_texttrace() record for paint order and opacity."""
    if not traces:
        return None
    ox, oy = span["origin"]
    sx0, sy0, sx1, sy1 = span["x0"], span["y0"], span["x1"], span["y1"]
    s_area = max(1e-6, (sx1 - sx0) * (sy1 - sy0))
    best = None
    best_score = -1.0
    for tr in traces:
        tb = tr["bbox"]
        # Quick reject if trace bbox is far away.
        if tb[2] < sx0 - 4.0 or tb[0] > sx1 + 4.0 or tb[3] < sy0 - 4.0 or tb[1] > sy1 + 4.0:
            continue
        # Check origin proximity against trace char origins first.
        origin_hit = False
        for ch in tr.get("chars") or ():
            co = ch[2]
            if abs(co[0] - ox) <= 1.0 and abs(co[1] - oy) <= 1.0:
                origin_hit = True
                break
        ix = max(0.0, min(sx1, tb[2]) - max(sx0, tb[0]))
        iy = max(0.0, min(sy1, tb[3]) - max(sy0, tb[1]))
        cov = (ix * iy) / s_area
        if not origin_hit and cov <= 0.15:
            continue
        size_match = 1.0 if abs(float(tr.get("size", 0.0)) - span["size"]) <= 0.75 else 0.0
        font_match = 0.5 if str(tr.get("font", "")) == span["font"] else 0.0
        score = (3.0 if origin_hit else 0.0) + cov + size_match + font_match
        if score > best_score:
            best_score = score
            best = tr
    return best


def _extract_drawings(page) -> tuple[list[dict], list[dict]]:
    """Extract stroked segments and filled interiors in unrotated PDF points with seqno."""
    strokes: list[dict] = []
    fills: list[dict] = []
    raw_drawings = page.get_drawings()

    def add_seg(
        p1: tuple[float, float],
        p2: tuple[float, float],
        width: float,
        seqno: int,
        drawing_index: int,
        color,
        stroke_opacity: float,
    ) -> None:
        pad = max(width / 2.0, 0.125)
        length = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        strokes.append(
            {
                "p1": p1,
                "p2": p2,
                "x0": min(p1[0], p2[0]) - pad,
                "y0": min(p1[1], p2[1]) - pad,
                "x1": max(p1[0], p2[0]) + pad,
                "y1": max(p1[1], p2[1]) + pad,
                "stroke_width": width,
                "half_width": pad,
                "length": length,
                "seqno": seqno,
                "drawing_index": drawing_index,
                "color": _color_tuple(color),
                "opacity": stroke_opacity,
            }
        )

    for drawing_index, dr in enumerate(raw_drawings):
        dr_type = str(dr.get("type") or "")
        seqno = int(dr.get("seqno", 0))
        stroke_opacity = float(1.0 if dr.get("stroke_opacity") is None else dr["stroke_opacity"])
        fill_opacity = float(1.0 if dr.get("fill_opacity") is None else dr["fill_opacity"])
        has_stroke = "s" in dr_type and dr.get("color") is not None and stroke_opacity > 0.01
        has_fill = "f" in dr_type and dr.get("fill") is not None and fill_opacity > 0.01
        stroke_width = float(dr.get("width") or 0.0)
        items = dr.get("items") or ()

        if has_stroke:
            for item in items:
                kind = item[0]
                if kind == "l":
                    p1 = (float(item[1].x), float(item[1].y))
                    p2 = (float(item[2].x), float(item[2].y))
                    add_seg(p1, p2, stroke_width, seqno, drawing_index, dr.get("color"), stroke_opacity)
                elif kind == "c":
                    pts = [(float(p.x), float(p.y)) for p in item[1:5]]
                    poly = bezier_points(pts, steps=12)
                    for a, b in zip(poly, poly[1:]):
                        add_seg(a, b, stroke_width, seqno, drawing_index, dr.get("color"), stroke_opacity)
                elif kind == "re":
                    r = item[1]
                    corners = [
                        (float(r.x0), float(r.y0)),
                        (float(r.x1), float(r.y0)),
                        (float(r.x1), float(r.y1)),
                        (float(r.x0), float(r.y1)),
                    ]
                    for a, b in zip(corners, corners[1:] + corners[:1]):
                        add_seg(a, b, stroke_width, seqno, drawing_index, dr.get("color"), stroke_opacity)
                elif kind == "qu":
                    q = item[1]
                    corners = [
                        (float(q.ul.x), float(q.ul.y)),
                        (float(q.ur.x), float(q.ur.y)),
                        (float(q.lr.x), float(q.lr.y)),
                        (float(q.ll.x), float(q.ll.y)),
                    ]
                    for a, b in zip(corners, corners[1:] + corners[:1]):
                        add_seg(a, b, stroke_width, seqno, drawing_index, dr.get("color"), stroke_opacity)

        if has_fill:
            rect = dr.get("rect")
            if rect is not None and rect.width > 0.0 and rect.height > 0.0:
                is_single_rect, subpaths = _extract_fill_subpaths(items)
                fills.append(
                    {
                        "x0": float(rect.x0),
                        "y0": float(rect.y0),
                        "x1": float(rect.x1),
                        "y1": float(rect.y1),
                        "width": float(rect.width),
                        "height": float(rect.height),
                        "seqno": seqno,
                        "drawing_index": drawing_index,
                        "fill": _color_tuple(dr.get("fill")),
                        "opacity": fill_opacity,
                        "item_kinds": tuple(item[0] for item in items),
                        "is_single_rect": is_single_rect,
                        "subpaths": subpaths,
                        "even_odd": bool(dr.get("even_odd", False)),
                    }
                )
    return strokes, fills


def _extract_images(page) -> list[dict]:
    images: list[dict] = []
    for index, info in enumerate(page.get_image_info(xrefs=True)):
        bbox = info.get("bbox")
        transform = info.get("transform")
        width_px = int(info.get("width", 0) or 0)
        height_px = int(info.get("height", 0) or 0)
        if not bbox or not transform or width_px <= 0 or height_px <= 0:
            continue
        x0, y0, x1, y1 = (float(v) for v in bbox)
        if x1 <= x0 or y1 <= y0:
            continue
        a, b, c, d = (float(v) for v in transform[:4])
        placed_w_pt = math.hypot(a, b)
        placed_h_pt = math.hypot(c, d)
        if placed_w_pt <= 1e-6 or placed_h_pt <= 1e-6:
            continue
        x_ppi = width_px / (placed_w_pt / 72.0)
        y_ppi = height_px / (placed_h_pt / 72.0)
        images.append(
            {
                "image_num": index,
                "xref": int(info.get("xref", 0) or 0),
                "x0": x0,
                "y0": y0,
                "x1": x1,
                "y1": y1,
                "width_px": width_px,
                "height_px": height_px,
                "placed_w_pt": placed_w_pt,
                "placed_h_pt": placed_h_pt,
                "x_ppi": x_ppi,
                "y_ppi": y_ppi,
                "digest": info.get("digest"),
            }
        )
    return images


def _verify_text_table_rows(
    tb: tuple[float, float, float, float], words: list[tuple]
) -> tuple[tuple[float, float, float, float], int, int] | None:
    """Verify a geometry-only strategy='text' table has >=3 rows with >=2 gutter-separated columns."""
    table_words = [
        w
        for w in words
        if w[2] > tb[0] - 1.0 and w[0] < tb[2] + 1.0 and w[3] > tb[1] - 1.0 and w[1] < tb[3] + 1.0
    ]
    if not table_words:
        return None

    # Group words into visual rows by vertical midpoint overlap.
    table_words.sort(key=lambda w: (0.5 * (w[1] + w[3]), w[0]))
    visual_rows: list[list[tuple]] = []
    for w in table_words:
        mid_y = 0.5 * (w[1] + w[3])
        wh = max(1.0, w[3] - w[1])
        if visual_rows:
            prev = visual_rows[-1]
            prev_mid = sum(0.5 * (pw[1] + pw[3]) for pw in prev) / len(prev)
            if abs(mid_y - prev_mid) <= 0.55 * wh:
                prev.append(w)
                continue
        visual_rows.append([w])

    # Split each visual row into horizontal cell clusters separated by a column gutter (>= max(8 pt, 1.15 * row_h)).
    cell_rows: list[list[tuple[float, float, float, float]]] = []
    for row_words in visual_rows:
        row_words.sort(key=lambda w: w[0])
        avg_h = sum(max(1.0, w[3] - w[1]) for w in row_words) / len(row_words)
        gutter = max(8.0, 1.15 * avg_h)
        cells: list[list[float]] = []
        for w in row_words:
            if cells and (w[0] - cells[-1][2]) < gutter:
                cells[-1][2] = max(cells[-1][2], float(w[2]))
                cells[-1][1] = min(cells[-1][1], float(w[1]))
                cells[-1][3] = max(cells[-1][3], float(w[3]))
            else:
                cells.append([float(w[0]), float(w[1]), float(w[2]), float(w[3])])
        if len(cells) >= 2:
            cell_rows.append([tuple(c) for c in cells])

    if len(cell_rows) < 3:
        return None

    # Cluster cell x-intervals into columns and confirm >=2 columns each populated across >=3 rows.
    col_buckets: list[list[float]] = []
    col_row_sets: list[set[int]] = []
    for r_idx, cells in enumerate(cell_rows):
        for c in cells:
            matched = False
            for b_idx, bucket in enumerate(col_buckets):
                # Same column if horizontal intervals overlap or share a close left/right edge.
                if min(c[2], bucket[1]) - max(c[0], bucket[0]) >= -4.0:
                    bucket[0] = min(bucket[0], c[0])
                    bucket[1] = max(bucket[1], c[2])
                    col_row_sets[b_idx].add(r_idx)
                    matched = True
                    break
            if not matched:
                col_buckets.append([c[0], c[2]])
                col_row_sets.append({r_idx})

    aligned_cols = [rows_set for rows_set in col_row_sets if len(rows_set) >= 3]
    if len(aligned_cols) < 2:
        return None
    populated_row_indices = set().union(*aligned_cols)
    if len(populated_row_indices) < 3:
        return None
    kept_cells = [c for r_idx in populated_row_indices for c in cell_rows[r_idx]]
    tight_box = (
        min(c[0] for c in kept_cells),
        min(c[1] for c in kept_cells),
        max(c[2] for c in kept_cells),
        max(c[3] for c in kept_cells),
    )
    return tight_box, len(populated_row_indices), len(aligned_cols)


def _join_spans_text(spans: list[dict], line_dir: tuple[float, float]) -> str:
    """Join consecutive spans along line_dir, inserting a space when TeX positioning replaces space glyphs."""
    if not spans:
        return ""
    ux, uy = line_dir
    parts: list[str] = [spans[0]["raw_text"]]
    prev = spans[0]
    _, prev_end = _box_projection(prev, ux, uy)
    for cur in spans[1:]:
        cur_start, cur_end = _box_projection(cur, ux, uy)
        gap = cur_start - prev_end
        needs_space = (
            not prev["raw_text"].endswith((" ", "\t"))
            and not cur["raw_text"].startswith((" ", "\t"))
            and gap >= 0.15 * min(prev["size"], cur["size"])
        )
        if needs_space:
            parts.append(" ")
        parts.append(cur["raw_text"])
        prev = cur
        prev_end = max(prev_end, cur_end)
    joined = re.sub(r"\s+", " ", "".join(parts).strip())
    return joined or " ".join(s["text"] for s in spans)


def _extract_tables(
    page,
    chrome_y_top: float = 0.0,
    chrome_y_bottom: float | None = None,
    rot_tuple: tuple[float, float, float, float, float, float] | None = None,
) -> list[dict]:
    """Detect ruled and geometry-only borderless tables without layout packages."""
    tables: list[dict] = []
    seen_boxes: list[tuple[float, float, float, float]] = []
    words = page.get_text("words")  # (x0, y0, x1, y1, word, block, line, word_no)
    for strategy in ("lines", "text"):
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                finder = page.find_tables(strategy=strategy, use_layout=False)
        except Exception:  # noqa: BLE001
            continue
        for table in getattr(finder, "tables", ()) or ():
            tb = tuple(float(v) for v in table.bbox)
            if tb[2] <= tb[0] or tb[3] <= tb[1]:
                continue
            rows = table.extract() or []
            populated_rows = 0
            populated_cols: set[int] = set()
            for row in rows:
                non_empty = [
                    ci for ci, cell in enumerate(row) if cell is not None and str(cell).strip()
                ]
                if len(non_empty) >= 2:
                    populated_rows += 1
                    populated_cols.update(non_empty)
            if populated_rows < 3 or len(populated_cols) < 2:
                continue
            col_count = len(populated_cols)
            if strategy == "text":
                verified = _verify_text_table_rows(tb, words)
                if verified is None:
                    continue
                tb, populated_rows, col_count = verified
            tb_vis = (
                _vis_box({"x0": tb[0], "y0": tb[1], "x1": tb[2], "y1": tb[3]}, rot_tuple)
                if rot_tuple is not None
                else {"x0": tb[0], "y0": tb[1], "x1": tb[2], "y1": tb[3]}
            )
            if chrome_y_bottom is not None and tb_vis["y0"] >= chrome_y_bottom:
                continue
            if chrome_y_top > 0 and tb_vis["y1"] <= chrome_y_top:
                continue
            # Deduplicate nearly identical table boxes across strategies.
            duplicate = False
            for prev in seen_boxes:
                ix = max(0.0, min(tb[2], prev[2]) - max(tb[0], prev[0]))
                iy = max(0.0, min(tb[3], prev[3]) - max(tb[1], prev[1]))
                area = max(1e-6, (tb[2] - tb[0]) * (tb[3] - tb[1]))
                if (ix * iy) / area >= 0.7:
                    duplicate = True
                    break
            if duplicate:
                continue
            seen_boxes.append(tb)
            tables.append(
                {
                    "x0": tb[0],
                    "y0": tb[1],
                    "x1": tb[2],
                    "y1": tb[3],
                    "rows": populated_rows,
                    "cols": col_count,
                    "strategy": strategy,
                }
            )
    return tables


def extract_page_record(page, page_num: int, pymupdf) -> dict:
    """Build one page record in unrotated PDF points using accurate glyph boxes."""
    flags = (
        (pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES & ~pymupdf.TEXT_MEDIABOX_CLIP)
        | pymupdf.TEXT_ACCURATE_BBOXES
    )
    raw_dict = page.get_text("dict", clip=pymupdf.INFINITE_RECT(), flags=flags)
    traces = page.get_texttrace()
    width = float(page.cropbox.width)
    height = float(page.cropbox.height)
    rendered_width = float(page.rect.width)
    rendered_height = float(page.rect.height)

    spans: list[dict] = []
    lines: list[dict] = []
    line_id = 0
    span_id = 0

    for block_id, block in enumerate(raw_dict.get("blocks", ())):
        if block.get("type", 0) != 0:
            continue
        for raw_line in block.get("lines", ()):
            line_dir = _unit_dir(float(raw_line["dir"][0]), float(raw_line["dir"][1]))
            line_spans: list[dict] = []
            for raw_span in raw_line.get("spans", ()):
                raw_text = str(raw_span.get("text", ""))
                text = raw_text.strip()
                if not text:
                    continue
                x0, y0, x1, y1 = (float(v) for v in raw_span["bbox"])
                if x1 <= x0 or y1 <= y0:
                    continue
                size = float(raw_span.get("size", 0.0))
                flags_val = int(raw_span.get("flags", 0))
                span = {
                    "id": span_id,
                    "line_id": line_id,
                    "block_id": block_id,
                    "text": text,
                    "raw_text": raw_text,
                    "x0": x0,
                    "y0": y0,
                    "x1": x1,
                    "y1": y1,
                    "origin": (float(raw_span["origin"][0]), float(raw_span["origin"][1])),
                    "dir": line_dir,
                    "size": size,
                    "flags": flags_val,
                    "is_bold": bool(flags_val & pymupdf.TEXT_FONT_BOLD)
                    or ("bold" in str(raw_span.get("font", "")).lower()),
                    "is_superscript_flag": bool(flags_val & pymupdf.TEXT_FONT_SUPERSCRIPT),
                    "font": str(raw_span.get("font", "")),
                    "color": _int_color_to_rgb(int(raw_span.get("color", 0))),
                    "alpha": float(raw_span.get("alpha", 255)) / 255.0,
                    "seqno": None,
                    "is_chrome": False,
                    "is_attached_script": False,
                }
                trace = _match_span_trace(span, traces)
                if trace is not None:
                    # PDF text rendering mode 3 is invisible (e.g. OCR text layer).
                    if int(trace.get("type", 0)) == 3:
                        continue
                    trace_opacity = float(trace.get("opacity", 1.0))
                    if trace_opacity <= 0.01:
                        continue
                    span["seqno"] = int(trace.get("seqno", 0))
                    span["alpha"] = min(span["alpha"], trace_opacity)
                elif span["alpha"] <= 0.01:
                    continue
                spans.append(span)
                line_spans.append(span)
                span_id += 1

            if line_spans:
                # Preserve spacing inside the line, including TeX-positioned word gaps without space glyphs.
                joined = _join_spans_text(line_spans, line_dir)
                dominant = max(line_spans, key=lambda s: len(s["text"]))
                seqnos = [s["seqno"] for s in line_spans if s["seqno"] is not None]
                lines.append(
                    {
                        "id": line_id,
                        "block_id": block_id,
                        "text": joined,
                        "x0": min(s["x0"] for s in line_spans),
                        "y0": min(s["y0"] for s in line_spans),
                        "x1": max(s["x1"] for s in line_spans),
                        "y1": max(s["y1"] for s in line_spans),
                        "origin": line_spans[0]["origin"],
                        "dir": line_dir,
                        "size": dominant["size"],
                        "is_bold": dominant["is_bold"],
                        "spans": line_spans,
                        "seqno": min(seqnos) if seqnos else None,
                        "is_chrome": False,
                    }
                )
                line_id += 1

    strokes, fills = _extract_drawings(page)
    images = _extract_images(page)

    # Retain visible texttrace operations (split into contiguous non-accent/accent sub-runs)
    # so same-baseline collisions coalesced by get_text("dict") remain detectable without false accent joins.
    trace_runs: list[dict] = []
    trace_run_id = 0
    for tr in traces:
        tr_type = int(tr.get("type", 0))
        if tr_type == 3 or float(tr.get("opacity", 1.0)) <= 0.01:
            continue
        chars = [c for c in (tr.get("chars") or ()) if chr(c[0]).strip()]
        if not chars:
            continue
        t_dir = _unit_dir(float(tr["dir"][0]), float(tr["dir"][1]))
        ux, uy = t_dir
        nx, ny = -uy, ux
        t_size = float(tr.get("size", 0.0))
        t_seqno = int(tr.get("seqno", 0))

        sub_groups: list[list] = []
        for ch in chars:
            ch_str = chr(ch[0])
            ch_is_acc = _is_accent_char(ch_str)
            if not sub_groups:
                sub_groups.append([ch])
                continue
            # Compare against the last real glyph: a zero-width ligature continuation would hide the ligature's advance.
            prev = next((c for c in reversed(sub_groups[-1]) if c[1] != -1), sub_groups[-1][-1])
            p_orig = prev[2]
            c_orig = ch[2]
            # OpenType ligatures (fi, fl, ff, ffi, ffl) expand to extra glyph-less (gid -1) chars at the
            # ligature glyph's origin; they continue the same word and are not a backward collision.
            if ch[1] == -1 and math.hypot(c_orig[0] - p_orig[0], c_orig[1] - p_orig[1]) <= 0.05 * max(1.0, t_size):
                sub_groups[-1].append(ch)
                continue
            prev_is_acc = _is_accent_char(chr(prev[0]))
            if ch_is_acc != prev_is_acc:
                sub_groups.append([ch])
                continue
            delta_n = abs((c_orig[0] - p_orig[0]) * nx + (c_orig[1] - p_orig[1]) * ny)
            p_u0, p_u1 = _box_projection(
                {"x0": float(prev[3][0]), "y0": float(prev[3][1]), "x1": float(prev[3][2]), "y1": float(prev[3][3])},
                ux,
                uy,
            )
            c_u0, _c_u1 = _box_projection(
                {"x0": float(ch[3][0]), "y0": float(ch[3][1]), "x1": float(ch[3][2]), "y1": float(ch[3][3])},
                ux,
                uy,
            )
            gap_u = c_u0 - p_u1
            if delta_n > 0.25 * max(1.0, t_size) or gap_u > 0.75 * max(1.0, t_size) or gap_u < -0.30 * max(1.0, t_size):
                sub_groups.append([ch])
            else:
                sub_groups[-1].append(ch)

        for grp in sub_groups:
            t_text = "".join(chr(c[0]) for c in grp).strip()
            if not t_text:
                continue
            x0 = min(float(c[3][0]) for c in grp)
            y0 = min(float(c[3][1]) for c in grp)
            x1 = max(float(c[3][2]) for c in grp)
            y1 = max(float(c[3][3]) for c in grp)
            if x1 <= x0 or y1 <= y0:
                continue
            origin = (float(grp[0][2][0]), float(grp[0][2][1]))
            box = {"x0": x0, "y0": y0, "x1": x1, "y1": y1}
            trace_runs.append(
                {
                    "id": trace_run_id,
                    "text": t_text,
                    "x0": x0,
                    "y0": y0,
                    "x1": x1,
                    "y1": y1,
                    "origin": origin,
                    "dir": t_dir,
                    "size": t_size,
                    "seqno": t_seqno,
                    "trace_type": tr_type,
                    "obb": _compute_obb(box, origin, t_dir, t_size),
                }
            )
            trace_run_id += 1

    return {
        "page": page_num,
        "width": width,
        "height": height,
        "rotation": int(page.rotation),
        "rotation_matrix": page.rotation_matrix,
        "rot_tuple": _rot_tuple(page),
        "rendered_width": rendered_width,
        "rendered_height": rendered_height,
        "spans": spans,
        "lines": lines,
        "trace_runs": trace_runs,
        "strokes": strokes,
        "fills": fills,
        "images": images,
        "tables": [],
        "chrome_top_edge": None,
        "chrome_bottom_edge": None,
    }


# ---------------------------------------------------------------------------
# Attached math scripts & overbar recognition
# ---------------------------------------------------------------------------


def detect_attached_scripts(spans: list[dict], profile_name: str = "article") -> set[tuple[int, int]]:
    """Return confirmed (script_id, base_id) pairs and mark attached script spans."""
    typst_subs = profile_name == "touying"
    attached_pairs: set[tuple[int, int]] = set()
    for script in spans:
        text = script["text"].strip()
        if not text or len(text) > 12:
            continue
        sx0, sy0, sx1, sy1 = script["x0"], script["y0"], script["x1"], script["y1"]
        s_ux, s_uy = script["dir"]
        s_nx, s_ny = -s_uy, s_ux  # downward normal for dir=(1,0)
        s_d0, s_d1 = _box_projection(script, s_ux, s_uy)
        s_len = max(1e-6, s_d1 - s_d0)
        s_h = max(1e-6, sy1 - sy0)
        s_orig_n = script["origin"][0] * s_nx + script["origin"][1] * s_ny

        for base in spans:
            if base["id"] == script["id"]:
                continue
            b_ux, b_uy = base["dir"]
            if s_ux * b_ux + s_uy * b_uy < 0.95:
                continue
            size_ratio = script["size"] / max(1e-6, base["size"])
            max_ratio = 0.90 if script["is_superscript_flag"] else 0.82
            if size_ratio > max_ratio or size_ratio < 0.25:
                continue
            b_orig_n = base["origin"][0] * s_nx + base["origin"][1] * s_ny
            delta_n = s_orig_n - b_orig_n
            # Baseline-shifted up (superscript, delta_n < 0) or down (subscript, delta_n > 0).
            is_sup = -0.95 * base["size"] <= delta_n <= -0.15 * base["size"]
            is_sub = 0.10 * base["size"] <= delta_n <= 0.65 * base["size"]
            b_d0, b_d1 = _box_projection(base, s_ux, s_uy)
            # Typst's synthesized #sub[] is 0.6 em with only ~0.07 em drop: accept it only for a short token
            # set flush against its base, so a separate small note beside a label is still body text.
            if (
                typst_subs
                and not (is_sup or is_sub)
                and size_ratio <= 0.65
                and 0.05 * base["size"] <= delta_n < 0.10 * base["size"]
                and len(text) <= 4
                and " " not in text
                and abs(s_d0 - b_d1) <= 0.12 * base["size"]
            ):
                is_sub = True
            if not (is_sup or is_sub):
                continue

            # Attaches near base's trailing edge (or leading edge for prescript).
            near_right = -0.35 * base["size"] <= (s_d0 - b_d1) <= 0.35 * base["size"]
            near_left = -0.35 * base["size"] <= (b_d0 - s_d1) <= 0.35 * base["size"]
            if not (near_right or near_left):
                continue

            # If they intersect, the intersection must stay within the attachment edge.
            # Ignore sub-0.05 pt touches from PDF coordinate rounding (e.g., flush Typst #sub[]).
            ov_d = max(0.0, min(s_d1, b_d1) - max(s_d0, b_d0))
            ov_x, ov_y = intersection(script, base)
            if ov_x > 0.05 and ov_y > 0.05:
                if ov_d > max(0.35 * base["size"], 2.5) or ov_d > 0.45 * s_len:
                    continue
                if ov_y > 0.55 * s_h and abs(s_uy) < 0.2:
                    continue
            script["is_attached_script"] = True
            attached_pairs.add((min(script["id"], base["id"]), max(script["id"], base["id"])))
            break
    return attached_pairs


def is_math_overbar(seg: dict, run: dict) -> bool:
    """True only when a thin, short local stroke sits over and tracks this glyph run."""
    size = max(1.0, run["size"])
    if seg["stroke_width"] > max(1.0, 0.12 * size):
        return False
    p1, p2 = seg["p1"], seg["p2"]
    seg_len = seg["length"]
    if seg_len <= 1e-6:
        return False
    sx, sy = (p2[0] - p1[0]) / seg_len, (p2[1] - p1[1]) / seg_len
    ux, uy = run["dir"]
    # Must be parallel to the glyph run's baseline.
    if abs(sx * ux + sy * uy) < 0.98:
        return False
    run_d0, run_d1 = _box_projection(run, ux, uy)
    run_len = max(1e-6, run_d1 - run_d0)
    seg_d0 = min(p1[0] * ux + p1[1] * uy, p2[0] * ux + p2[1] * uy)
    seg_d1 = max(p1[0] * ux + p1[1] * uy, p2[0] * ux + p2[1] * uy)

    # Short and local: must track this run rather than extending far past like an axis/rule.
    pad_d = 0.40 * size
    if seg_d0 < run_d0 - pad_d or seg_d1 > run_d1 + pad_d:
        return False
    if seg_len > max(run_len + 0.5 * size, 1.8 * size) or seg_len > 6.0 * size:
        return False
    # Must overlap the glyph run longitudinally.
    if min(seg_d1, run_d1) - max(seg_d0, run_d0) < 0.45 * min(seg_len, run_len):
        return False

    # Project onto downward normal n = (-uy, ux); overbar must sit cleanly above the glyph ink top.
    nx, ny = -uy, ux
    obb = run.get("obb")
    if obb is not None:
        run_n0 = obb["n0"]
    else:
        run_n0, _run_n1 = _box_projection(run, nx, ny)
    seg_n = 0.5 * ((p1[0] * nx + p1[1] * ny) + (p2[0] * nx + p2[1] * ny))
    return (run_n0 - 0.35 * size) <= seg_n and (seg_n + seg["half_width"]) <= (run_n0 + 0.05)


# ---------------------------------------------------------------------------
# Slide / Deck Chrome Detection (runs BEFORE body geometry checks in beamer)
# ---------------------------------------------------------------------------


_ROMAN_RE = re.compile(
    r"^(?=[ivxlcdm]+$)m{0,3}(?:cm|cd|d?c{0,3})(?:xc|xl|l?x{0,3})(?:ix|iv|v?i{0,3})$",
    re.I,
)
_EXPLICIT_COUNTER_RE = re.compile(
    r"\b(?:page|slide|frame|p\.)\s+(?:\d+|[ivxlcdm]+)(?:\s*(?:of|/)\s*(?:\d+|[ivxlcdm]+))?\b",
    re.I,
)
_STANDALONE_RATIO_COUNTER_RE = re.compile(
    r"^\s*[\(\[]?\s*\d+\s*(?:of|/)\s*\d+\s*[\)\]]?\s*$",
    re.I,
)
_TRAILING_RATIO_COUNTER_RE = re.compile(
    r"((?:[—–\-|·•:\(\[]\s*|\s+))\d+\s*(?:of|/)\s*\d+(\s*[\)\]]?\s*)$",
    re.I,
)
_LEADING_RATIO_COUNTER_RE = re.compile(
    r"^(\s*[\(\[]?\s*)\d+\s*(?:of|/)\s*\d+(\s*(?:[\)\]]\s*|[—–\-|·•:]\s*))",
    re.I,
)
_TRAILING_EDGE_COUNTER_RE = re.compile(
    r"((?:[—–\-|·•:]\s*|\(\s*|\[\s*))(?P<tok>\d+|[ivxlcdm]+)(\s*[\)\]]?\s*)$",
    re.I,
)
_LEADING_EDGE_COUNTER_RE = re.compile(
    r"^(\s*[\(\[]?\s*)(?P<tok>\d+|[ivxlcdm]+)(\s*(?:[\)\]]\s*|[—–\-|·•:]\s*))",
    re.I,
)


def _is_counter_token(token: str) -> bool:
    return token.isdigit() or bool(_ROMAN_RE.fullmatch(token))


def _normalize_chrome_text(text: str) -> str:
    """Normalize only page-counter tokens (never arbitrary embedded numbers in titles)."""
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return ""
    # Standalone Arabic or Roman page counter (with optional decorative brackets/dashes).
    bare = re.sub(r"^[\(\[\-–—\s]+|[\)\]\-–—\s]+$", "", cleaned)
    if bare and _is_counter_token(bare):
        return "<n>"

    def _replace_explicit(match: re.Match[str]) -> str:
        parts = re.findall(r"[A-Za-z0-9]+", match.group(0))
        # Ensure the token after page/slide/frame is digits or a valid Roman numeral.
        if len(parts) >= 2 and _is_counter_token(parts[1]):
            return "<n>"
        return match.group(0)

    if _STANDALONE_RATIO_COUNTER_RE.fullmatch(cleaned):
        return "<n>"

    cleaned = _EXPLICIT_COUNTER_RE.sub(_replace_explicit, cleaned)
    cleaned = _TRAILING_RATIO_COUNTER_RE.sub(r"\1<n>\2", cleaned)
    cleaned = _LEADING_RATIO_COUNTER_RE.sub(r"\1<n>\2", cleaned)

    def _replace_edge(match: re.Match[str]) -> str:
        if _is_counter_token(match.group("tok")):
            return f"{match.group(1)}<n>{match.group(3)}"
        return match.group(0)

    cleaned = _TRAILING_EDGE_COUNTER_RE.sub(_replace_edge, cleaned)
    cleaned = _LEADING_EDGE_COUNTER_RE.sub(_replace_edge, cleaned)
    return re.sub(r"\s+", " ", cleaned).strip().lower()


def _box_inside(inner: dict, outer: dict, tol: float = 0.5) -> bool:
    return (
        inner["x0"] >= outer["x0"] - tol
        and inner["y0"] >= outer["y0"] - tol
        and inner["x1"] <= outer["x1"] + tol
        and inner["y1"] <= outer["y1"] + tol
    )


def _find_header_banner(page: dict) -> dict | None:
    """Return the full-width top header banner fill (visual coords) holding the slide title, if any."""
    rot = page["rot_tuple"]
    w, h = page["rendered_width"], page["rendered_height"]
    banners = [
        vf
        for vf in (_vis_box(fill, rot) for fill in page["fills"])
        if vf["y0"] <= 1.0 and vf["x0"] <= 1.0 and vf["x1"] >= w - 1.0 and 0.06 * h <= vf["y1"] <= 0.20 * h
    ]
    return max(banners, key=lambda vf: vf["y1"], default=None)


def _mark_banner_header(page: dict) -> None:
    """Keep the banner title as audience text; mark banner text right of it (section tag) and the footer strip as chrome."""
    banner = page["banner"]
    rot = page["rot_tuple"]
    # A banner slide reserves the bottom 6% for its footer (body margin ends above it), so footer labels are chrome
    # even on a single-slide render where repetition cannot identify them.
    footer_top = 0.94 * page["rendered_height"]
    footer = [ln for ln in page["lines"] if _vis_box(ln, rot)["y0"] >= footer_top]
    for ln in footer:
        ln["is_chrome"] = True
        ln["chrome_band"] = "bottom"
        for span in ln["spans"]:
            span["is_chrome"] = True
    if footer:
        footer_edge = min(_vis_box(ln, rot)["y0"] for ln in footer)
        prior = page.get("chrome_bottom_edge")
        page["chrome_bottom_edge"] = footer_edge if prior is None else min(prior, footer_edge)
    inside = [(ln, _vis_box(ln, rot)) for ln in page["lines"] if _box_inside(_vis_box(ln, rot), banner)]
    if inside:
        _title_ln, title_vis = max(inside, key=lambda item: (item[0]["size"], -item[1]["x0"]))
        for ln, vis in inside:
            if vis["x0"] >= title_vis["x1"]:
                ln["is_chrome"] = True
                ln["chrome_band"] = "top"
                for span in ln["spans"]:
                    span["is_chrome"] = True
    page["chrome_top_edge"] = banner["y1"]


def assign_slide_chrome(pages: list[dict], profile_name: str) -> None:
    """Identify repeating top/bottom 7% chrome lines and repeated decorative paths/images in visual coords."""
    if not PROFILES[profile_name].get("deck"):
        return
    use_banner = bool(PROFILES[profile_name].get("header_banner"))
    for page in pages:
        page["banner"] = _find_header_banner(page) if use_banner else None

    # 1. Text chrome across >= 2 slides in outer 7% top/bottom visual bands.
    if len(pages) >= 2:
        candidates: list[tuple[int, dict, dict, str, str, float]] = []
        for page in pages:
            rot = page["rot_tuple"]
            w = page["rendered_width"]
            h = page["rendered_height"]
            scale = _scale_factor(profile_name, w)
            top_limit = 0.07 * h
            bottom_limit = 0.93 * h
            for line in page["lines"]:
                vis = _vis_box(line, rot)
                # Banner text (title + section tag) is classified per slide, not by repetition.
                if page["banner"] is not None and _box_inside(vis, page["banner"]):
                    continue
                mid_y = 0.5 * (vis["y0"] + vis["y1"])
                if mid_y <= top_limit:
                    band = "top"
                elif mid_y >= bottom_limit:
                    band = "bottom"
                else:
                    continue
                norm = _normalize_chrome_text(line["text"])
                if not norm:
                    continue
                candidates.append((page["page"], line, vis, band, norm, scale))

        # Cluster by (band, norm_text) and matching visual position across >= 2 distinct pages.
        by_key: dict[tuple[str, str], list[tuple[int, dict, dict, float]]] = {}
        for page_num, line, vis, band, norm, scale in candidates:
            by_key.setdefault((band, norm), []).append((page_num, line, vis, scale))

        for (band, _norm), items in by_key.items():
            if len({p for p, _, _, _ in items}) < 2:
                continue
            clusters: list[list[tuple[int, dict, dict, float]]] = []
            for item in items:
                p_num, _line, vis, scale = item
                y_tol = 2.5 * scale
                x_tol = 4.5 * scale
                placed = False
                for cluster in clusters:
                    ref_vis = cluster[0][2]
                    same_y = abs(vis["y0"] - ref_vis["y0"]) <= y_tol and abs(vis["y1"] - ref_vis["y1"]) <= y_tol
                    same_x = abs(vis["x0"] - ref_vis["x0"]) <= x_tol or abs(vis["x1"] - ref_vis["x1"]) <= x_tol
                    if same_y and same_x:
                        cluster.append(item)
                        placed = True
                        break
                if not placed:
                    clusters.append([item])
            for cluster in clusters:
                if len({p for p, _, _, _ in cluster}) >= 2:
                    for _, line, _, _ in cluster:
                        line["is_chrome"] = True
                        line["chrome_band"] = band
                        for span in line["spans"]:
                            span["is_chrome"] = True

        # Record reserved inner chrome edges per page in visual coordinates.
        for page in pages:
            rot = page["rot_tuple"]
            top_lines = [_vis_box(ln, rot) for ln in page["lines"] if ln.get("is_chrome") and ln.get("chrome_band") == "top"]
            bottom_lines = [_vis_box(ln, rot) for ln in page["lines"] if ln.get("is_chrome") and ln.get("chrome_band") == "bottom"]
            page["chrome_top_edge"] = max((v["y1"] for v in top_lines), default=None)
            page["chrome_bottom_edge"] = min((v["y0"] for v in bottom_lines), default=None)

    for page in pages:
        if page["banner"] is not None:
            _mark_banner_header(page)

    # 2. Mark repeated decorative drawings/images and full-page backgrounds so G13 ignores them.
    if len(pages) >= 2:
        fill_sig_pages: dict[tuple, set[int]] = {}
        stroke_sig_pages: dict[tuple, set[int]] = {}
        image_sig_pages: dict[tuple, set[int]] = {}
        for page in pages:
            pnum = page["page"]
            rot = page["rot_tuple"]
            for fill in page["fills"]:
                vf = _vis_box(fill, rot)
                sig = (
                    round(vf["x0"], 0),
                    round(vf["y0"], 0),
                    round(vf["x1"], 0),
                    round(vf["y1"], 0),
                    tuple(round(c, 2) for c in fill["fill"]) if fill["fill"] else None,
                )
                fill["_repeat_sig"] = sig
                fill_sig_pages.setdefault(sig, set()).add(pnum)
            for seg in page["strokes"]:
                vp1 = _vis_point(seg["p1"], rot)
                vp2 = _vis_point(seg["p2"], rot)
                sig = (
                    round(vp1[0], 0),
                    round(vp1[1], 0),
                    round(vp2[0], 0),
                    round(vp2[1], 0),
                    round(seg["stroke_width"], 1),
                    tuple(round(c, 2) for c in seg["color"]) if seg["color"] else None,
                )
                seg["_repeat_sig"] = sig
                stroke_sig_pages.setdefault(sig, set()).add(pnum)
            for img in page["images"]:
                vi = _vis_box(img, rot)
                sig = (
                    round(vi["x0"], 0),
                    round(vi["y0"], 0),
                    round(vi["x1"], 0),
                    round(vi["y1"], 0),
                    img["width_px"],
                    img["height_px"],
                    img["digest"],
                )
                img["_repeat_sig"] = sig
                image_sig_pages.setdefault(sig, set()).add(pnum)

        for page in pages:
            rot = page["rot_tuple"]
            w, h = page["rendered_width"], page["rendered_height"]
            for fill in page["fills"]:
                vf = _vis_box(fill, rot)
                fw, fh = vf["x1"] - vf["x0"], vf["y1"] - vf["y0"]
                in_band = vf["y1"] <= 0.15 * h or vf["y0"] >= 0.88 * h
                small_or_bar = fw <= 0.20 * w or fh <= 0.15 * h
                fill["is_repeated_chrome"] = (
                    len(fill_sig_pages.get(fill.get("_repeat_sig"), ())) >= 2
                    and (in_band or small_or_bar)
                )
            # Group strokes per drawing to distinguish repeated decorative rules/frames from body multi-segment plots.
            drawing_counts: dict[int, int] = {}
            for seg in page["strokes"]:
                drawing_counts[seg["drawing_index"]] = drawing_counts.get(seg["drawing_index"], 0) + 1
            for seg in page["strokes"]:
                vs = _vis_box(seg, rot)
                in_band = vs["y1"] <= 0.15 * h or vs["y0"] >= 0.88 * h
                simple_rule = drawing_counts.get(seg["drawing_index"], 1) <= 2
                seg["is_repeated_chrome"] = (
                    len(stroke_sig_pages.get(seg.get("_repeat_sig"), ())) >= 2
                    and (in_band or simple_rule)
                )
            for img in page["images"]:
                vi = _vis_box(img, rot)
                in_band = vi["y1"] <= 0.15 * h or vi["y0"] >= 0.88 * h
                small_logo = (vi["x1"] - vi["x0"]) <= 0.20 * w and (vi["y1"] - vi["y0"]) <= 0.20 * h
                img["is_repeated_chrome"] = (
                    len(image_sig_pages.get(img.get("_repeat_sig"), ())) >= 2
                    and (in_band or small_logo)
                )


# ---------------------------------------------------------------------------
# Geometry, Graphic Clearance, Image DPI, and Typography Floor Checks
# ---------------------------------------------------------------------------


def _build_text_runs(page: dict) -> list[dict]:
    """Group non-colliding consecutive same-baseline spans inside a line into text runs."""
    runs: list[dict] = []
    run_id = 0
    for line in page["lines"]:
        ux, uy = line["dir"]
        nx, ny = -uy, ux
        current: dict | None = None
        for span in line["spans"]:
            if span["is_chrome"]:
                continue
            span_obb = _compute_obb(span, span["origin"], span["dir"], span["size"])
            s_d0, s_d1 = span_obb["u0"], span_obb["u1"]
            s_orig_n = span["origin"][0] * nx + span["origin"][1] * ny
            span_is_accent = _is_accent_text(span["text"])
            can_merge = False
            if (
                current is not None
                and not span["is_attached_script"]
                and not current["is_attached_script"]
                and not span_is_accent
                and not _is_accent_text(current["text"])
            ):
                c_d0, c_d1 = current["obb"]["u0"], current["obb"]["u1"]
                c_orig_n = current["origin"][0] * nx + current["origin"][1] * ny
                same_baseline = abs(s_orig_n - c_orig_n) <= 0.18 * min(span["size"], current["size"])
                gap_d = s_d0 - c_d1
                min_len = min(max(1e-6, s_d1 - s_d0), max(1e-6, c_d1 - c_d0))
                # Merge ordinary forward same-baseline runs; keep genuine collisions separate!
                if same_baseline and (-max(0.6, 0.12 * min_len) <= gap_d <= 0.75 * max(span["size"], current["size"])):
                    can_merge = True
            if can_merge and current is not None:
                current["spans"].append(span)
                current["x0"] = min(current["x0"], span["x0"])
                current["y0"] = min(current["y0"], span["y0"])
                current["x1"] = max(current["x1"], span["x1"])
                current["y1"] = max(current["y1"], span["y1"])
                current["obb"] = {
                    "u": current["obb"]["u"],
                    "n": current["obb"]["n"],
                    "u0": min(current["obb"]["u0"], span_obb["u0"]),
                    "u1": max(current["obb"]["u1"], span_obb["u1"]),
                    "n0": min(current["obb"]["n0"], span_obb["n0"]),
                    "n1": max(current["obb"]["n1"], span_obb["n1"]),
                }
                current["text"] = _join_spans_text(current["spans"], line["dir"])
                seqnos = [s["seqno"] for s in current["spans"] if s["seqno"] is not None]
                current["seqno"] = min(seqnos) if seqnos else None
            else:
                current = {
                    "id": run_id,
                    "line_id": line["id"],
                    "text": span["text"],
                    "x0": span["x0"],
                    "y0": span["y0"],
                    "x1": span["x1"],
                    "y1": span["y1"],
                    "origin": span["origin"],
                    "dir": span["dir"],
                    "size": span["size"],
                    "seqno": span["seqno"],
                    "is_attached_script": span["is_attached_script"],
                    "obb": span_obb,
                    "spans": [span],
                }
                runs.append(current)
                run_id += 1
    return runs


def _runs_are_accent_pair(first: dict, second: dict) -> bool:
    """True when one run is a combining/accent/macron glyph positioned over its base glyph."""
    first_acc = _is_accent_text(first["text"])
    second_acc = _is_accent_text(second["text"])
    if first_acc == second_acc:
        return False
    acc, base = (first, second) if first_acc else (second, first)
    ux, uy = base["dir"]
    if ux * acc["dir"][0] + uy * acc["dir"][1] < 0.98:
        return False
    base_size = max(1.0, base["size"])
    if acc["size"] > 1.25 * base_size:
        return False
    nx, ny = -uy, ux
    delta_n = (acc["origin"][0] - base["origin"][0]) * nx + (acc["origin"][1] - base["origin"][1]) * ny
    if not (-0.85 * base_size <= delta_n <= 0.30 * base_size):
        return False
    a_obb = acc["obb"]
    b_obb = base["obb"]
    return min(a_obb["u1"], b_obb["u1"]) > max(a_obb["u0"], b_obb["u0"])


def _runs_are_attached_script_pair(first: dict, second: dict, attached_pairs: set[tuple[int, int]]) -> bool:
    for sa in first["spans"]:
        for sb in second["spans"]:
            key = (min(sa["id"], sb["id"]), max(sa["id"], sb["id"]))
            if key in attached_pairs:
                return True
    return False


def _same_baseline_ordinary_boundary(first: dict, second: dict) -> bool:
    """Skip ordinary forward same-baseline boundaries within the same extracted line."""
    if first["line_id"] != second["line_id"]:
        return False
    ux, uy = first["dir"]
    if ux * second["dir"][0] + uy * second["dir"][1] < 0.98:
        return False
    nx, ny = -uy, ux
    n1 = first["origin"][0] * nx + first["origin"][1] * ny
    n2 = second["origin"][0] * nx + second["origin"][1] * ny
    if abs(n1 - n2) > 0.20 * min(first["size"], second["size"]):
        return False
    a0, a1 = first["obb"]["u0"], first["obb"]["u1"]
    b0, b1 = second["obb"]["u0"], second["obb"]["u1"]
    ov_d = max(0.0, min(a1, b1) - max(a0, b0))
    min_len = min(max(1e-6, a1 - a0), max(1e-6, b1 - b0))
    return ov_d <= max(0.6, 0.12 * min_len)


def inspect_page_text_and_edges(
    page: dict, profile_name: str, attached_pairs: set[tuple[int, int]]
) -> list[dict]:
    issues: list[dict] = []
    profile = PROFILES[profile_name]
    rot = page["rot_tuple"]
    width, height = page["rendered_width"], page["rendered_height"]
    scale = _scale_factor(profile_name, width)

    # 1. Out-of-crop overflow, outer edge insets, and Beamer chrome collisions (in visual display coords).
    for line in page["lines"]:
        vis = _vis_box(line, rot)
        overflow_edges: list[str] = []
        overflow_amt = 0.0
        if vis["x0"] < -0.5:
            overflow_edges.append("left")
            overflow_amt = max(overflow_amt, -vis["x0"])
        if vis["y0"] < -0.5:
            overflow_edges.append("top")
            overflow_amt = max(overflow_amt, -vis["y0"])
        if vis["x1"] > width + 0.5:
            overflow_edges.append("right")
            overflow_amt = max(overflow_amt, vis["x1"] - width)
        if vis["y1"] > height + 0.5:
            overflow_edges.append("bottom")
            overflow_amt = max(overflow_amt, vis["y1"] - height)
        if overflow_edges:
            issues.append(
                {
                    "severity": "warning",
                    "code": "text_overflow",
                    "page": page["page"],
                    "text": line["text"],
                    "edges": overflow_edges,
                    "overflow_points": round(overflow_amt, 2),
                }
            )
            continue

        if line["is_chrome"]:
            continue

        if profile.get("deck"):
            top_chrome = page["chrome_top_edge"]
            bottom_chrome = page["chrome_bottom_edge"]
            if bottom_chrome is not None and vis["y1"] > bottom_chrome + 0.5:
                issues.append(
                    {
                        "severity": "warning",
                        "code": "footer_collision",
                        "page": page["page"],
                        "text": line["text"],
                        "zone": "footer",
                        "overlap_points": round(vis["y1"] - bottom_chrome, 2),
                    }
                )
            elif (
                top_chrome is not None
                and vis["y0"] < top_chrome - 0.5
                and not (page.get("banner") is not None and _box_inside(vis, page["banner"]))
            ):
                issues.append(
                    {
                        "severity": "warning",
                        "code": "header_collision",
                        "page": page["page"],
                        "text": line["text"],
                        "zone": "header",
                        "overlap_points": round(top_chrome - vis["y0"], 2),
                    }
                )
            edge_x = profile["edge_margin_x"] * scale
            edge_y = profile["edge_margin_y"] * scale
            if (
                vis["x0"] < edge_x - 0.5
                or width - vis["x1"] < edge_x - 0.5
                or vis["y0"] < edge_y - 0.5
                or height - vis["y1"] < edge_y - 0.5
            ):
                issues.append(
                    {
                        "severity": "warning",
                        "code": "text_near_page_edge",
                        "page": page["page"],
                        "text": line["text"],
                    }
                )
        else:
            margin = profile["edge_margin"]
            if (
                vis["x0"] < margin
                or vis["y0"] < margin
                or width - vis["x1"] < margin
                or height - vis["y1"] < margin
            ):
                issues.append(
                    {
                        "severity": "warning",
                        "code": "text_near_page_edge",
                        "page": page["page"],
                        "text": line["text"],
                    }
                )

    # 2. Disjoint text-run intersections and tight clearance via OBB / SAT (including rotated & 1-char labels).
    runs = _build_text_runs(page)
    min_gap = profile["minimum_gap"] * scale
    for idx, first in enumerate(runs):
        for second in runs[idx + 1 :]:
            if _runs_are_attached_script_pair(first, second, attached_pairs):
                continue
            if _runs_are_accent_pair(first, second):
                continue
            if _same_baseline_ordinary_boundary(first, second):
                continue
            rel = _obb_relation(first["obb"], second["obb"])
            if rel["parallel"]:
                ov_u, ov_n = rel["ov_u"], rel["ov_n"]
                min_len, min_h = rel["min_len"], rel["min_h"]
                if rel["overlap"]:
                    if ov_u >= max(0.5, 0.20 * min_len) and ov_n >= max(0.5, 0.25 * min_h):
                        issues.append(
                            {
                                "severity": "error",
                                "code": "text_overlap",
                                "page": page["page"],
                                "text": [first["text"], second["text"]],
                                "overlap_points": [round(ov_u, 2), round(ov_n, 2)],
                            }
                        )
                        continue
                # Tight perpendicular clearance (vertical for horizontal text, horizontal for 90-deg text).
                if ov_u >= 0.25 * min_len and 0.0 <= rel["gap_n"] < min_gap:
                    axis = "vertical" if abs(first["dir"][0]) >= 0.7 else "horizontal"
                    issues.append(
                        {
                            "severity": "warning",
                            "code": "tight_text_clearance",
                            "page": page["page"],
                            "text": [first["text"], second["text"]],
                            "axis": axis,
                            "gap_points": round(rel["gap_n"], 2),
                        }
                    )
                    continue
                # Tight along-baseline clearance.
                if ov_n >= 0.25 * min_h and 0.0 <= rel["gap_u"] < min_gap:
                    axis = "horizontal" if abs(first["dir"][0]) >= 0.7 else "vertical"
                    issues.append(
                        {
                            "severity": "warning",
                            "code": "tight_text_clearance",
                            "page": page["page"],
                            "text": [first["text"], second["text"]],
                            "axis": axis,
                            "gap_points": round(rel["gap_u"], 2),
                        }
                    )
            elif rel["overlap"]:
                axes = rel["axes"]
                a_hit = axes[0][0] >= max(0.5, 0.20 * axes[0][1]) and axes[1][0] >= max(0.5, 0.25 * axes[1][1])
                b_hit = axes[2][0] >= max(0.5, 0.20 * axes[2][1]) and axes[3][0] >= max(0.5, 0.25 * axes[3][1])
                if a_hit or b_hit:
                    ox, oy = intersection(first, second)
                    issues.append(
                        {
                            "severity": "error",
                            "code": "text_overlap",
                            "page": page["page"],
                            "text": [first["text"], second["text"]],
                            "overlap_points": [round(ox, 2), round(oy, 2)],
                        }
                    )

    # 3. Catch colliding separate text operations that get_text("dict") coalesced into a single span
    #    (e.g. rotated single-digit tick labels placed on the same baseline with overlapping origins).
    reported_overlap_pairs = {
        tuple(sorted(item["text"]))
        for item in issues
        if item["code"] == "text_overlap"
    }
    trace_runs = page.get("trace_runs") or []
    for idx, first in enumerate(trace_runs):
        ux, uy = first["dir"]
        nx, ny = -uy, ux
        for second in trace_runs[idx + 1 :]:
            if ux * second["dir"][0] + uy * second["dir"][1] < 0.98:
                continue
            # Do not collide a single fill+stroke text operation (type 0 + type 1 at same origin) with itself.
            if (
                {first["trace_type"], second["trace_type"]} == {0, 1}
                and first["text"] == second["text"]
                and abs(first["seqno"] - second["seqno"]) <= 1
                and math.hypot(first["origin"][0] - second["origin"][0], first["origin"][1] - second["origin"][1]) <= 0.5
                and abs(first["size"] - second["size"]) <= 0.5
            ):
                continue
            if _runs_are_accent_pair(first, second):
                continue
            rel = _obb_relation(first["obb"], second["obb"])
            if not (rel["parallel"] and rel["overlap"]):
                continue
            ov_d, ov_n = rel["ov_u"], rel["ov_n"]
            # Require genuine overlap along the reading axis (not just ascender/descender touch).
            if ov_d < max(0.75, 0.25 * rel["min_len"]) or ov_n < 0.45 * rel["min_h"]:
                continue
            # Skip if this pair is an attached script (one much smaller and baseline-shifted).
            small_r, big_r = (first, second) if first["size"] <= second["size"] else (second, first)
            if small_r["size"] <= 0.82 * big_r["size"]:
                delta_n = abs(
                    (small_r["origin"][0] - big_r["origin"][0]) * nx
                    + (small_r["origin"][1] - big_r["origin"][1]) * ny
                )
                if delta_n >= 0.10 * big_r["size"]:
                    continue
            pair_key = tuple(sorted((first["text"], second["text"])))
            if pair_key in reported_overlap_pairs:
                continue
            # Skip if already reported as part of a larger span overlap covering these exact boxes.
            if any(
                item["code"] == "text_overlap"
                and first["text"] in " ".join(item["text"])
                and second["text"] in " ".join(item["text"])
                for item in issues
            ):
                continue
            reported_overlap_pairs.add(pair_key)
            issues.append(
                {
                    "severity": "error",
                    "code": "text_overlap",
                    "page": page["page"],
                    "text": [first["text"], second["text"]],
                    "overlap_points": [round(ov_d, 2), round(ov_n, 2)],
                }
            )
    return issues


def inspect_graphic_clearance(page: dict, profile_name: str) -> list[dict]:
    """Check text runs against strokes, filled interiors, and embedded images with paint-order panel exemption."""
    issues: list[dict] = []
    profile = PROFILES[profile_name]
    scale = _scale_factor(profile_name, page["rendered_width"])
    min_gap = profile["graphic_gap"] * scale
    runs = _build_text_runs(page)

    for run in runs:
        rw = max(1e-6, run["x1"] - run["x0"])
        rh = max(1e-6, run["y1"] - run["y0"])
        best_overlap: tuple[float, str, dict] | None = None
        best_tight: tuple[float, str, dict] | None = None

        # A. Strokes (with exact segment-to-rect distance and overbar suppression).
        for seg in page["strokes"]:
            # Fast AABB rejection.
            if (
                seg["x1"] < run["x0"] - min_gap
                or seg["x0"] > run["x1"] + min_gap
                or seg["y1"] < run["y0"] - min_gap
                or seg["y0"] > run["y1"] + min_gap
            ):
                continue
            if is_math_overbar(seg, run):
                continue
            raw_dist = segment_to_rect_distance(seg, run)
            clearance = raw_dist - seg["half_width"]
            if clearance <= 0.0:
                cand = (0.0, "stroke", {"stroke_width": round(seg["stroke_width"], 2)})
                if best_overlap is None:
                    best_overlap = cand
            elif clearance < min_gap:
                # Require meaningful projection alignment for non-intersecting tight clearance.
                ox, oy = intersection(run, seg)
                if ox >= 0.15 * rw or oy >= 0.15 * rh or raw_dist < min_gap:
                    if best_tight is None or clearance < best_tight[0]:
                        best_tight = (clearance, "stroke", {"stroke_width": round(seg["stroke_width"], 2)})

        # B. Filled interiors (exempt full-canvas fills & padded containing panels painted BEFORE text;
        #    evaluate actual polygon/curve geometry for non-rectangular fills).
        for fill in page["fills"]:
            if (
                fill["x1"] < run["x0"] - min_gap
                or fill["x0"] > run["x1"] + min_gap
                or fill["y1"] < run["y0"] - min_gap
                or fill["y0"] > run["y1"] + min_gap
            ):
                continue
            painted_before = run["seqno"] is None or fill["seqno"] < run["seqno"]
            if painted_before and _is_full_canvas(fill, page["width"], page["height"]):
                continue
            intersects, contained, geom_dist = _fill_geometry_relation(run, fill)
            if intersects:
                if contained and painted_before:
                    if geom_dist >= min_gap:
                        continue  # Padded containing panel painted behind text: exempt!
                    if best_tight is None or geom_dist < best_tight[0]:
                        best_tight = (geom_dist, "fill", {"occluding": False})
                else:
                    # Partial intersection OR late occluding fill painted after text.
                    occluding = not painted_before
                    cand = (0.0, "fill", {"occluding": occluding})
                    if best_overlap is None:
                        best_overlap = cand
            elif geom_dist < min_gap:
                ox, oy = intersection(run, fill)
                if not fill.get("is_single_rect", True) or ox >= 0.15 * rw or oy >= 0.15 * rh:
                    if best_tight is None or geom_dist < best_tight[0]:
                        best_tight = (geom_dist, "fill", {"occluding": False})

        # C. Embedded images (exempt full-canvas background images).
        for img in page["images"]:
            if _is_full_canvas(img, page["width"], page["height"]):
                continue
            ox, oy = intersection(run, img)
            if ox > 0.0 and oy > 0.0:
                cand = (0.0, "image", {"xref": img["xref"]})
                if best_overlap is None:
                    best_overlap = cand
            else:
                dist = box_distance(run, img)
                if dist < min_gap and (ox >= 0.15 * rw or oy >= 0.15 * rh):
                    if best_tight is None or dist < best_tight[0]:
                        best_tight = (dist, "image", {"xref": img["xref"]})

        if best_overlap is not None:
            _, kind, meta = best_overlap
            issues.append(
                {
                    "severity": "warning",
                    "code": "text_graphic_overlap",
                    "page": page["page"],
                    "text": run["text"],
                    "graphic_kind": kind,
                    "gap_points": 0.0,
                    **meta,
                }
            )
        elif best_tight is not None:
            dist, kind, meta = best_tight
            issues.append(
                {
                    "severity": "warning",
                    "code": "tight_text_graphic_clearance",
                    "page": page["page"],
                    "text": run["text"],
                    "graphic_kind": kind,
                    "gap_points": round(dist, 2),
                    **meta,
                }
            )
    return issues


def inspect_embedded_images(pages: list[dict], profile_name: str) -> list[dict]:
    """Flag embedded raster placements whose transformed effective DPI falls below the profile floor."""
    min_dpi = PROFILES[profile_name]["min_image_dpi"]
    issues: list[dict] = []
    for page in pages:
        for img in page["images"]:
            effective_dpi = min(img["x_ppi"], img["y_ppi"])
            if effective_dpi < min_dpi:
                issues.append(
                    {
                        "severity": "warning",
                        "code": "low_dpi_image",
                        "page": page["page"],
                        "image_num": img["image_num"],
                        "xref": img["xref"],
                        "x_ppi": round(img["x_ppi"], 1),
                        "y_ppi": round(img["y_ppi"], 1),
                        "min_dpi": min_dpi,
                        "width_px": img["width_px"],
                        "height_px": img["height_px"],
                    }
                )
    return issues


def _is_perimeter_frame_border(segs: list[dict], box: dict, page: dict) -> bool:
    """True when stroke segments form only an axis-aligned slide/panel border rather than plot/diagram art."""
    x0, y0, x1, y1 = box["x0"], box["y0"], box["x1"], box["y1"]
    for s in segs:
        p1, p2 = s["p1"], s["p2"]
        pad = max(1.5, s["half_width"] + 1.0)
        is_vert = abs(p1[0] - p2[0]) <= 0.5
        is_horiz = abs(p1[1] - p2[1]) <= 0.5
        if not (is_vert or is_horiz):
            return False
        on_edge = (
            (is_vert and (abs(p1[0] - x0) <= pad or abs(p1[0] - x1) <= pad))
            or (is_horiz and (abs(p1[1] - y0) <= pad or abs(p1[1] - y1) <= pad))
        )
        if not on_edge:
            return False

    w, h = x1 - x0, y1 - y0
    if w >= 0.80 * page["width"] and h >= 0.80 * page["height"]:
        return True
    wraps_text = any(
        not ln["is_chrome"]
        and x0 - 1.0 <= ln["x0"]
        and x1 + 1.0 >= ln["x1"]
        and y0 - 1.0 <= ln["y0"]
        and y1 + 1.0 >= ln["y1"]
        for ln in page["lines"]
    )
    return wraps_text


def _content_artwork_boxes(page: dict, profile_name: str) -> list[dict]:
    """Return bounding boxes of non-chrome, non-backdrop content artwork (images + vector artwork)."""
    scale = _scale_factor(profile_name, page["rendered_width"])
    boxes: list[dict] = []
    for img in page["images"]:
        if img.get("is_repeated_chrome") or _is_full_canvas(img, page["width"], page["height"]):
            continue
        if (img["x1"] - img["x0"]) >= 16.0 * scale and (img["y1"] - img["y0"]) >= 16.0 * scale:
            boxes.append(img)

    # Group non-chrome strokes by drawing_index to find vector artwork clusters (plots, diagrams).
    drawing_groups: dict[int, list[dict]] = {}
    for seg in page["strokes"]:
        if seg.get("is_repeated_chrome"):
            continue
        drawing_groups.setdefault(seg["drawing_index"], []).append(seg)

    border_drawing_ids: set[int] = set()
    # Count artwork regions from multi-segment drawings or non-trivial curved/2D paths.
    for didx, segs in drawing_groups.items():
        x0 = min(s["x0"] for s in segs)
        y0 = min(s["y0"] for s in segs)
        x1 = max(s["x1"] for s in segs)
        y1 = max(s["y1"] for s in segs)
        box = {"x0": x0, "y0": y0, "x1": x1, "y1": y1}
        if _is_perimeter_frame_border(segs, box, page):
            border_drawing_ids.add(didx)
            continue
        w, h = x1 - x0, y1 - y0
        if w >= 20.0 * scale and h >= 20.0 * scale and len(segs) >= 2:
            boxes.append(box)

    non_chrome_segments = [
        s
        for s in page["strokes"]
        if not s.get("is_repeated_chrome") and s["drawing_index"] not in border_drawing_ids
    ]
    # Also treat dense clusters of separate single-line drawings (e.g. Matplotlib/PyMuPDF plot primitives).
    if not boxes and len(non_chrome_segments) >= 3:
        non_rule_segs = [
            s
            for s in non_chrome_segments
            if not (abs(s["p1"][1] - s["p2"][1]) <= 1.0 and s["length"] >= 0.75 * page["width"])
            and not (abs(s["p1"][0] - s["p2"][0]) <= 1.0 and s["length"] >= 0.75 * page["height"])
        ]
        if len(non_rule_segs) >= 3:
            x0 = min(s["x0"] for s in non_rule_segs)
            y0 = min(s["y0"] for s in non_rule_segs)
            x1 = max(s["x1"] for s in non_rule_segs)
            y1 = max(s["y1"] for s in non_rule_segs)
            box = {"x0": x0, "y0": y0, "x1": x1, "y1": y1}
            if (
                (x1 - x0) >= 25.0 * scale
                and (y1 - y0) >= 20.0 * scale
                and not _is_perimeter_frame_border(non_rule_segs, box, page)
            ):
                boxes.append(box)

    # Non-backdrop fills (e.g. bar-chart bars or filled shapes that do not just wrap text).
    non_backdrop_fills: list[dict] = []
    for fill in page["fills"]:
        if fill.get("is_repeated_chrome") or _is_full_canvas(fill, page["width"], page["height"]):
            continue
        if fill["width"] < 6.0 * scale and fill["height"] < 6.0 * scale:
            continue  # Isolated tiny bullet dot.
        if fill["height"] < 3.0 * scale or fill["width"] < 3.0 * scale:
            continue  # Decorative rule/bar.
        # Check if this fill is merely a text backdrop panel.
        wraps_text = any(
            not ln["is_chrome"]
            and fill["x0"] <= ln["x0"]
            and fill["x1"] >= ln["x1"]
            and fill["y0"] <= ln["y0"]
            and fill["y1"] >= ln["y1"]
            for ln in page["lines"]
        )
        if not wraps_text:
            non_backdrop_fills.append(fill)

    if len(non_backdrop_fills) >= 2:
        x0 = min(f["x0"] for f in non_backdrop_fills)
        y0 = min(f["y0"] for f in non_backdrop_fills)
        x1 = max(f["x1"] for f in non_backdrop_fills)
        y1 = max(f["y1"] for f in non_backdrop_fills)
        if (x1 - x0) >= 20.0 * scale and (y1 - y0) >= 16.0 * scale:
            boxes.append({"x0": x0, "y0": y0, "x1": x1, "y1": y1})
    elif len(non_backdrop_fills) == 1:
        f = non_backdrop_fills[0]
        if any(k == "c" for k in f.get("item_kinds", ())) and f["width"] >= 20.0 * scale and f["height"] >= 20.0 * scale:
            boxes.append(f)

    return boxes


def inspect_font_size_floors(page: dict, profile_name: str) -> list[dict]:
    """Warn on non-chrome, non-script text below profile body/figure-label size floors."""
    profile = PROFILES[profile_name]
    scale = _scale_factor(profile_name, page["rendered_width"])
    font_scale = _font_floor_scale(profile_name, page["rendered_width"])
    rot = page["rot_tuple"]
    body_floor = profile["min_body_pt"] * font_scale
    label_floor = profile["min_label_pt"] * font_scale
    tol = 0.15 * font_scale  # Accommodates TeX pt (72/72.27 bp = 0.9963 bp) rounding.

    artwork = _content_artwork_boxes(page, profile_name)
    tables = page.get("tables") or []
    proximity = 18.0 * scale
    table_proximity = 12.0 * scale

    issues: list[dict] = []
    for line in page["lines"]:
        if line["is_chrome"]:
            continue
        eligible = [s for s in line["spans"] if not s["is_chrome"] and not s["is_attached_script"]]
        if not eligible:
            continue
        # Classify line as figure/table label if visually rotated or near content artwork/table.
        vis_d = _vis_dir(line["dir"], rot)
        is_rotated = abs(vis_d[1]) > 0.2
        near_artwork = any(box_distance(line, box) <= proximity for box in artwork)
        near_table = any(box_distance(line, tbl) <= table_proximity for tbl in tables)
        is_label = profile_name == "standalone" or is_rotated or near_artwork or near_table
        floor = label_floor if is_label else body_floor
        role = "figure_label" if is_label else "body"

        small_spans = [s for s in eligible if s["size"] < floor - tol]
        if small_spans:
            smallest = min(small_spans, key=lambda s: s["size"])
            text = " ".join(s["text"] for s in small_spans)
            issues.append(
                {
                    "severity": "warning",
                    "code": "small_text",
                    "page": page["page"],
                    "text": text,
                    "font_size_pt": round(smallest["size"], 2),
                    "min_font_size_pt": round(floor, 2),
                    "role": role,
                }
            )
    return issues


# ---------------------------------------------------------------------------
# Slide / Deck Checks (G6, G9, G10, G11, G13)
# ---------------------------------------------------------------------------


def parse_page_ranges(spec: str, page_count: int) -> set[int]:
    pages: set[int] = set()
    for part in spec.split(","):
        token = part.strip()
        if not token:
            raise ValueError(f"empty page range token in {spec!r}")
        if "-" in token:
            pieces = token.split("-", 1)
            try:
                start, end = int(pieces[0]), int(pieces[1])
            except ValueError as exc:
                raise ValueError(f"invalid page range {token!r}") from exc
            if start <= 0 or end < start:
                raise ValueError(f"invalid page range {token!r}")
            for p in range(start, end + 1):
                if p > page_count:
                    raise ValueError(f"results page {p} exceeds document page count ({page_count})")
                pages.add(p)
        else:
            try:
                p = int(token)
            except ValueError as exc:
                raise ValueError(f"invalid page number {token!r}") from exc
            if p <= 0 or p > page_count:
                raise ValueError(f"results page {p} is out of range 1..{page_count}")
            pages.add(p)
    return pages


def _count_audience_words(page: dict) -> int:
    total = 0
    for line in page["lines"]:
        if line["is_chrome"]:
            continue
        for token in line["text"].split():
            if any(ch.isalnum() for ch in token):
                total += 1
    return total


def _median(values: list[float]) -> float:
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    return ordered[mid] if n % 2 else 0.5 * (ordered[mid - 1] + ordered[mid])


def _infer_slide_title(page: dict) -> tuple[dict | None, str]:
    """Infer slide title from the first distinctive larger line near the visual top; return (title, status)."""
    rot = page["rot_tuple"]
    vis_w = page["rendered_width"]
    vis_h = page["rendered_height"]
    scale = _scale_factor("beamer", vis_w)
    # A header banner holds the slide title itself, so search from the banner top.
    banner = page.get("banner")
    top_bound = banner["y0"] if banner is not None else (page["chrome_top_edge"] or 0.0)
    max_title_y = 0.30 * vis_h

    audience_items: list[tuple[dict, dict, tuple[float, float]]] = []
    for ln in page["lines"]:
        if ln["is_chrome"]:
            continue
        vis_d = _vis_dir(ln["dir"], rot)
        if abs(vis_d[1]) >= 0.2:
            continue
        audience_items.append((ln, _vis_box(ln, rot), _vis_point(ln["origin"], rot)))

    if not audience_items:
        return None, "missing"

    top_candidates = sorted(
        (item for item in audience_items if item[1]["y0"] >= top_bound - 0.5 and item[1]["y0"] <= max_title_y),
        key=lambda item: (round(item[1]["y0"], 1), item[1]["x0"]),
    )
    if not top_candidates:
        return None, "missing"

    # Estimate body size from lines below the first top candidate (or all audience lines).
    first_y = top_candidates[0][1]["y0"]
    later_sizes = [ln["size"] for ln, vb, _ in audience_items if vb["y0"] > first_y + 1.5 * top_candidates[0][0]["size"]]
    body_size = _median(later_sizes) if later_sizes else _median([ln["size"] for ln, _, _ in audience_items])

    distinctive = [
        item
        for item in top_candidates
        if item[0]["size"] >= 1.15 * body_size
        or (item[0]["size"] >= body_size + 1.5 * scale)
        or (item[0]["is_bold"] and item[0]["size"] >= 1.08 * body_size)
    ]
    if not distinctive:
        return None, "ambiguous"

    first_ln, first_vb, first_orig = distinctive[0]
    # Ambiguity check: another horizontally separated equal-size distinctive line on the same top row.
    same_row = [
        item
        for item in distinctive[1:]
        if abs(item[1]["y0"] - first_vb["y0"]) <= 0.4 * first_ln["size"]
        and abs(item[0]["size"] - first_ln["size"]) <= 0.5 * scale
        and item[1]["x0"] - first_vb["x1"] > 8.0 * scale
    ]
    if same_row:
        return None, "ambiguous"

    # Join adjacent same-style title lines directly below the first title line.
    title_lines = [first_ln]
    last_vb = first_vb
    for ln, vb, orig in top_candidates:
        if ln["id"] == first_ln["id"]:
            continue
        if vb["y0"] <= last_vb["y0"]:
            continue
        vgap = vb["y0"] - last_vb["y1"]
        same_style = (
            abs(ln["size"] - first_ln["size"]) <= 0.5 * scale
            and ln["is_bold"] == first_ln["is_bold"]
            and abs(orig[0] - first_orig[0]) <= 4.0 * scale
        )
        if same_style and -0.2 * first_ln["size"] <= vgap <= 0.85 * first_ln["size"]:
            title_lines.append(ln)
            last_vb = vb
        elif vgap > 0.85 * first_ln["size"]:
            break

    return (
        {
            "text": " ".join(ln["text"] for ln in title_lines),
            "x0": first_orig[0],
            "baseline_y": first_orig[1],
            "center_y": 0.5 * (first_vb["y0"] + last_vb["y1"]),
            "size": first_ln["size"],
            "line_ids": {ln["id"] for ln in title_lines},
            "page": page["page"],
        },
        "ok",
    )


def _detect_cover_slide(
    pages: list[dict],
    slide_titles: dict[int, tuple[dict | None, str]],
    results_pages: set[int] | None,
) -> bool:
    """Return True only when page 1 has genuine cover/title-slide geometry (never when in --results-pages)."""
    if len(pages) < 2:
        return False
    if results_pages is not None and 1 in results_pages:
        return False
    p1 = pages[0]
    rot = p1["rot_tuple"]
    vis_w = p1["rendered_width"]
    vis_h = p1["rendered_height"]
    scale = _scale_factor("beamer", vis_w)
    audience = [ln for ln in p1["lines"] if not ln["is_chrome"]]
    if not audience:
        return True

    later_titles = [
        t
        for pnum, (t, status) in slide_titles.items()
        if pnum >= 2 and status == "ok" and t is not None
    ]
    p1_title, p1_status = slide_titles.get(1, (None, "missing"))
    if p1_status == "ok" and p1_title is not None and later_titles:
        med_x = _median([t["x0"] for t in later_titles])
        med_y = _median([t["baseline_y"] for t in later_titles])
        med_size = _median([t["size"] for t in later_titles])
        matches_body_header = (
            abs(p1_title["baseline_y"] - med_y) <= 4.0 * scale
            and abs(p1_title["x0"] - med_x) <= 8.0 * scale
            and p1_title["size"] <= 1.15 * med_size
        )
        if matches_body_header:
            return False

    largest = max(audience, key=lambda ln: ln["size"])
    largest_vis = _vis_box(largest, rot)
    if largest_vis["y0"] > 0.22 * vis_h:
        return True
    later_sizes = [t["size"] for t in later_titles]
    if later_sizes and largest["size"] > 1.18 * _median(later_sizes):
        return True
    return False


def _is_bannerless_bookend(page: dict) -> bool:
    """True for a banner-deck cover or section divider: no header banner and its largest text sits below the top 22%."""
    if page.get("banner") is not None:
        return False
    audience = [ln for ln in page["lines"] if not ln["is_chrome"]]
    if not audience:
        return True
    largest = max(audience, key=lambda ln: ln["size"])
    return _vis_box(largest, page["rot_tuple"])["y0"] > 0.22 * page["rendered_height"]


def inspect_deck(
    pages: list[dict], results_pages: set[int] | None, profile_name: str = "beamer"
) -> tuple[list[dict], list[dict]]:
    """Run slide-deck checks (G6, G9, G10, G11, G13) and return (issues, per_slide_metrics)."""
    uses_banner = bool(PROFILES[profile_name].get("header_banner"))
    issues: list[dict] = []
    slide_titles: dict[int, tuple[dict | None, str]] = {}
    visual_evidence: dict[int, dict] = {}
    visual_flags: dict[int, bool] = {}

    for page in pages:
        pnum = page["page"]
        slide_titles[pnum] = _infer_slide_title(page)
        scale = _scale_factor("beamer", page["rendered_width"])
        body_images = [
            img
            for img in page["images"]
            if not img.get("is_repeated_chrome")
            and not _is_full_canvas(img, page["width"], page["height"])
            and (img["x1"] - img["x0"]) >= 20.0 * scale
            and (img["y1"] - img["y0"]) >= 20.0 * scale
        ]
        # Content drawings exclude pure images already counted.
        all_artwork = _content_artwork_boxes(page, profile_name)
        content_drawings = [box for box in all_artwork if "xref" not in box]
        tables = page.get("tables") or []
        has_visual = bool(body_images or content_drawings or tables)
        visual_flags[pnum] = has_visual
        visual_evidence[pnum] = {
            "body_images": len(body_images),
            "content_drawings": len(content_drawings),
            "tables": len(tables),
            "has_visual": has_visual,
        }

    is_cover_p1 = _detect_cover_slide(pages, slide_titles, results_pages)
    explicit_results = results_pages is not None
    results_set = results_pages or set()

    comparable_titles: list[dict] = []
    slide_metrics: list[dict] = []

    for page in pages:
        pnum = page["page"]
        scale = _scale_factor("beamer", page["rendered_width"])
        is_cover = pnum == 1 and is_cover_p1
        is_results = pnum in results_set
        word_count = _count_audience_words(page)
        max_words = 60 if is_results else 80
        title, title_status = slide_titles[pnum]
        ev = visual_evidence[pnum]

        slide_metrics.append(
            {
                "page": pnum,
                "is_cover": is_cover,
                "is_results_page": is_results,
                "word_count": word_count,
                "max_words": max_words,
                "title": title["text"] if title else None,
                "title_status": "cover" if is_cover else title_status,
                "chrome_lines": [ln["text"] for ln in page["lines"] if ln["is_chrome"]],
                "visual_evidence": ev,
            }
        )

        # G9: Word budget (strictly above 60 on results pages, 80 on other slides).
        if word_count > max_words:
            issues.append(
                {
                    "severity": "warning",
                    "code": "slide_word_budget",
                    "rule": "G9",
                    "page": pnum,
                    "word_count": word_count,
                    "max_words": max_words,
                    "is_results_page": is_results,
                }
            )

        # G13: Text-only results slide (or candidate when --results-pages is omitted).
        if not ev["has_visual"]:
            if explicit_results:
                if is_results:
                    issues.append(
                        {
                            "severity": "warning",
                            "code": "text_only_results_slide",
                            "rule": "G13",
                            "page": pnum,
                            "candidate": False,
                            "word_count": word_count,
                            "visual_evidence": ev,
                        }
                    )
            elif not is_cover and not (uses_banner and _is_bannerless_bookend(page)) and word_count > 0:
                issues.append(
                    {
                        "severity": "warning",
                        "code": "text_only_results_slide",
                        "rule": "G13",
                        "page": pnum,
                        "candidate": True,
                        "word_count": word_count,
                        "visual_evidence": ev,
                    }
                )

        if not is_cover and title is not None:
            # Banner decks compare only banner titles; cover and section-divider slides have no banner.
            # The banner centers 1- and 2-line titles vertically, so compare the title block center, not the first baseline.
            if not uses_banner:
                comparable_titles.append({**title, "align_y": title["baseline_y"], "scale": scale})
            elif page.get("banner") is not None:
                comparable_titles.append({**title, "align_y": title["center_y"], "scale": scale})
            # G6: Period-ending slide title (allow ellipsis '...').
            stripped = title["text"].rstrip()
            if stripped.endswith(".") and not stripped.endswith("..."):
                issues.append(
                    {
                        "severity": "warning",
                        "code": "title_ends_with_period",
                        "rule": "G6",
                        "page": pnum,
                        "text": title["text"],
                    }
                )

        # G11: Oversized numeric-dominant non-title body callout (span-level runs inside body lines).
        if not is_cover:
            title_ids = title["line_ids"] if title else set()
            body_lines = [
                ln for ln in page["lines"] if not ln["is_chrome"] and ln["id"] not in title_ids
            ]
            body_floor = PROFILES[profile_name]["min_body_pt"] * _font_floor_scale(profile_name, page["rendered_width"])
            body_span_sizes = [
                s["size"]
                for ln in body_lines
                for s in ln["spans"]
                if not s["is_chrome"] and not s["is_attached_script"]
            ]
            median_body = _median(body_span_sizes) if body_span_sizes else body_floor
            callout_threshold = max(1.5 * median_body, 1.5 * body_floor)
            for ln in body_lines:
                oversized_groups: list[list[dict]] = []
                current_grp: list[dict] = []
                for sp in ln["spans"]:
                    if sp["is_chrome"] or sp["is_attached_script"]:
                        continue
                    if sp["size"] >= callout_threshold - 0.1 * scale:
                        current_grp.append(sp)
                    else:
                        if current_grp:
                            oversized_groups.append(current_grp)
                            current_grp = []
                if current_grp:
                    oversized_groups.append(current_grp)

                for grp in oversized_groups:
                    grp_text = _join_spans_text(grp, ln["dir"])
                    digits = sum(ch.isdigit() for ch in grp_text)
                    letters = sum(ch.isalpha() for ch in grp_text)
                    if digits >= 1 and digits >= letters:
                        max_sz = max(sp["size"] for sp in grp)
                        issues.append(
                            {
                                "severity": "warning",
                                "code": "oversized_numeric_callout",
                                "rule": "G11",
                                "page": pnum,
                                "text": grp_text,
                                "font_size_pt": round(max_sz, 2),
                                "threshold_pt": round(callout_threshold, 2),
                            }
                        )

    # G10: Cross-slide title alignment drift (> 2 pt at 16 cm width against largest cluster).
    if len(comparable_titles) >= 2:
        best_cluster: list[dict] = []
        for anchor in comparable_titles:
            tol = 2.0 * anchor["scale"]
            cluster = [
                cand
                for cand in comparable_titles
                if abs(cand["x0"] - anchor["x0"]) <= tol
                and abs(cand["align_y"] - anchor["align_y"]) <= tol
            ]
            if len(cluster) > len(best_cluster) or (
                len(cluster) == len(best_cluster)
                and cluster
                and min(c["page"] for c in cluster) < min(c["page"] for c in best_cluster)
            ):
                best_cluster = cluster

        ref_x = _median([c["x0"] for c in best_cluster])
        ref_y = _median([c["align_y"] for c in best_cluster])
        for cand in comparable_titles:
            tol = 2.0 * cand["scale"]
            dx = cand["x0"] - ref_x
            dy = cand["align_y"] - ref_y
            if abs(dx) > tol or abs(dy) > tol:
                issues.append(
                    {
                        "severity": "warning",
                        "code": "title_alignment_drift",
                        "rule": "G10",
                        "page": cand["page"],
                        "text": cand["text"],
                        "dx_points": round(dx, 2),
                        "dy_points": round(dy, 2),
                        "tolerance_points": round(tol, 2),
                        "reference_origin": [round(ref_x, 2), round(ref_y, 2)],
                    }
                )

    return issues, slide_metrics


# ---------------------------------------------------------------------------
# TeX Compiler Log Parser (--log, --max-overfull-pt)
# ---------------------------------------------------------------------------


_OVERFULL_RE = re.compile(
    r"Overfull \\([hv]box) \(([0-9]+(?:\.[0-9]+)?)pt too (?:wide|high)\)(.*)"
)
_UNDEF_REF_RE = re.compile(
    r"(?:LaTeX|Package \S+) Warning:\s+Reference [`']([^'`]+)'(?:\s+on page ([A-Za-z0-9.\-]+))?\s+undefined(?:\s+on input line (\d+))?",
    re.I,
)
_UNDEF_CITE_RE = re.compile(
    r"(?:LaTeX|Package \S+) Warning:\s+Citation [`']([^'`]+)'(?:\s+on page ([A-Za-z0-9.\-]+))?\s+undefined(?:\s+on input line (\d+))?",
    re.I,
)
_BIBLATEX_CITE_RE = re.compile(
    r"Package biblatex Warning:\s+The following entry could not be found\s+in the database:\s*(\S+)",
    re.I,
)
_SUMMARY_UNDEF_REF_RE = re.compile(r"There were undefined references\.", re.I)
_SUMMARY_UNDEF_CITE_RE = re.compile(r"There were undefined citations\.", re.I)
_MISSING_CHAR_RE = re.compile(
    r"Missing character:\s+There is no (.+?) in font ([^!\n]+)!?"
)
_FONT_SUB_RE = re.compile(
    r"LaTeX Font Warning:\s+(Font shape [`'][^'`]+' undefined.*|Size substitutions with differences.*)",
    re.I,
)
_SUMMARY_FONT_SUB_RE = re.compile(
    r"LaTeX Font Warning:\s+Some font shapes were not available, defaults substituted\.",
    re.I,
)
_LINE_RANGE_RE = re.compile(r"(?:at|on input)\s+lines?\s+(\d+(?:--\d+)?)")
_PAGE_MARKER_RE = re.compile(r"(?:^|[\s)])\[(-?\d+)(?=\s|\]|$|\{|<)")


def _parse_log_page_token(page_str: str) -> int | str:
    return int(page_str) if page_str.isdigit() else page_str


def _join_log_records(text: str) -> list[str]:
    """Fold TeX's indented continuation lines into logical log records."""
    records: list[str] = []
    for raw_line in text.splitlines():
        if raw_line.startswith(("               ", "(Font)         ")) and records:
            records[-1] = records[-1] + " " + raw_line.strip()
        else:
            records.append(raw_line)
    return records


def parse_tex_log(log_path: Path, max_overfull_pt: float = 2.0) -> list[dict]:
    """Parse a TeX build .log for overfull boxes, undefined refs/citations, missing glyphs, and font substitutions."""
    if not log_path.is_file():
        raise RuntimeError(f"cannot read log file: {log_path}")
    try:
        raw_text = log_path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise RuntimeError(f"cannot read log file {log_path}: {exc}") from exc

    issues: list[dict] = []
    has_individual_ref = False
    has_individual_cite = False
    has_individual_font = False
    saw_summary_ref = False
    saw_summary_cite = False
    saw_summary_font = False
    current_page: int = 1

    for record in _join_log_records(raw_text):
        stripped = record.strip()
        if not stripped:
            continue

        overfull = _OVERFULL_RE.search(stripped)
        if overfull:
            box_kind, mag_str, tail = overfull.groups()
            magnitude = float(mag_str)
            if magnitude > max_overfull_pt:
                entry: dict = {
                    "severity": "warning",
                    "code": f"log_overfull_{box_kind}",
                    "magnitude_pt": round(magnitude, 2),
                    "max_overfull_pt": max_overfull_pt,
                    "message": stripped,
                    "page": current_page,
                }
                line_match = _LINE_RANGE_RE.search(tail)
                if line_match:
                    entry["source_lines"] = line_match.group(1)
                issues.append(entry)
            continue

        ref_match = _UNDEF_REF_RE.search(stripped)
        if ref_match:
            has_individual_ref = True
            ref_name, page_str, line_str = ref_match.groups()
            entry = {
                "severity": "error",
                "code": "log_undefined_reference",
                "reference": ref_name,
                "message": stripped,
            }
            if page_str:
                entry["page"] = _parse_log_page_token(page_str)
            if line_str:
                entry["source_lines"] = line_str
            issues.append(entry)
            continue

        cite_match = _UNDEF_CITE_RE.search(stripped)
        if cite_match:
            has_individual_cite = True
            cite_key, page_str, line_str = cite_match.groups()
            entry = {
                "severity": "error",
                "code": "log_undefined_citation",
                "citation": cite_key,
                "message": stripped,
            }
            if page_str:
                entry["page"] = _parse_log_page_token(page_str)
            if line_str:
                entry["source_lines"] = line_str
            issues.append(entry)
            continue

        bib_match = _BIBLATEX_CITE_RE.search(stripped)
        if bib_match:
            has_individual_cite = True
            issues.append(
                {
                    "severity": "error",
                    "code": "log_undefined_citation",
                    "citation": bib_match.group(1),
                    "message": stripped,
                }
            )
            continue

        missing_char = _MISSING_CHAR_RE.search(stripped)
        if missing_char:
            issues.append(
                {
                    "severity": "error",
                    "code": "log_missing_glyph",
                    "character": missing_char.group(1).strip(),
                    "font": missing_char.group(2).strip(),
                    "message": stripped,
                }
            )
            continue

        if _SUMMARY_UNDEF_REF_RE.search(stripped):
            saw_summary_ref = True
            continue
        if _SUMMARY_UNDEF_CITE_RE.search(stripped):
            saw_summary_cite = True
            continue
        if _SUMMARY_FONT_SUB_RE.search(stripped):
            saw_summary_font = True
            continue

        font_sub = _FONT_SUB_RE.search(stripped)
        if font_sub:
            has_individual_font = True
            entry = {
                "severity": "warning",
                "code": "log_font_substitution",
                "message": stripped,
            }
            line_match = _LINE_RANGE_RE.search(stripped)
            if line_match:
                entry["source_lines"] = line_match.group(1)
            issues.append(entry)
            continue

        # In TeX logs, each [N] shipout marks one completed physical page regardless of \pagenumbering resets.
        if not stripped.startswith(("Overfull", "Underfull", "LaTeX", "Package", "Missing", "File:")):
            for _page_match in _PAGE_MARKER_RE.finditer(stripped):
                current_page += 1

    # Emit summary lines only when no individual lines were folded into them.
    if saw_summary_ref and not has_individual_ref:
        issues.append(
            {
                "severity": "error",
                "code": "log_undefined_reference",
                "message": "LaTeX Warning: There were undefined references.",
            }
        )
    if saw_summary_cite and not has_individual_cite:
        issues.append(
            {
                "severity": "error",
                "code": "log_undefined_citation",
                "message": "LaTeX Warning: There were undefined citations.",
            }
        )
    if saw_summary_font and not has_individual_font:
        issues.append(
            {
                "severity": "warning",
                "code": "log_font_substitution",
                "message": "LaTeX Font Warning: Some font shapes were not available, defaults substituted.",
            }
        )

    return issues


# ---------------------------------------------------------------------------
# Color, WCAG Contrast, Machado CVD, Rendering, Contact Sheets, and Diffing
# ---------------------------------------------------------------------------


def _srgb_to_linear_scalar(channel: float) -> float:
    c = max(0.0, min(1.0, channel))
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _rgb_to_linear(rgb: tuple[float, float, float]) -> tuple[float, float, float]:
    return (
        _srgb_to_linear_scalar(rgb[0]),
        _srgb_to_linear_scalar(rgb[1]),
        _srgb_to_linear_scalar(rgb[2]),
    )


def _linear_luminance(lin_rgb: tuple[float, float, float]) -> float:
    return 0.2126 * lin_rgb[0] + 0.7152 * lin_rgb[1] + 0.0722 * lin_rgb[2]


def _contrast_from_linear(lin_a: tuple[float, float, float], lin_b: tuple[float, float, float]) -> float:
    la = _linear_luminance(lin_a)
    lb = _linear_luminance(lin_b)
    lighter, darker = (la, lb) if la >= lb else (lb, la)
    return (lighter + 0.05) / (darker + 0.05)


def _apply_matrix_linear(
    lin_rgb: tuple[float, float, float], matrix: tuple[tuple[float, float, float], ...]
) -> tuple[float, float, float]:
    r, g, b = lin_rgb
    return tuple(
        max(0.0, min(1.0, row[0] * r + row[1] * g + row[2] * b))
        for row in matrix
    )


def wcag_contrast_floor(size_pt: float, is_bold: bool, profile_name: str, page_width: float) -> float:
    effective_pt = (
        size_pt * (SLIDE_DISPLAY_WIDTH_PT / page_width)
        if PROFILES[profile_name].get("deck") and page_width > 0
        else size_pt
    )
    if effective_pt >= 18.0 or (is_bold and effective_pt >= 14.0):
        return PROFILES[profile_name]["large_contrast_ratio"]
    return PROFILES[profile_name]["min_contrast_ratio"]


def _pixmap_to_rgb_array(pix, np):
    return np.frombuffer(pix.samples, dtype=np.uint8).reshape((pix.height, pix.width, pix.n)).copy()


def _rgb_array_to_pixmap(array, pymupdf, np):
    arr = np.ascontiguousarray(array, dtype=np.uint8)
    h, w, _ = arr.shape
    return pymupdf.Pixmap(pymupdf.csRGB, w, h, arr.tobytes(), False)


def _transform_image_cvd(img_rgb, matrix, np):
    """Apply a Machado 3x3 matrix in linear sRGB and convert back to uint8 sRGB."""
    srgb = img_rgb.astype(np.float32) / 255.0
    linear = np.where(srgb <= 0.04045, srgb / 12.92, np.power((srgb + 0.055) / 1.055, 2.4))
    mat = np.asarray(matrix, dtype=np.float32)
    sim_lin = np.clip(linear @ mat.T, 0.0, 1.0)
    sim_srgb = np.where(
        sim_lin <= 0.0031308,
        12.92 * sim_lin,
        1.055 * np.power(np.maximum(sim_lin, 1e-12), 1.0 / 2.4) - 0.055,
    )
    return np.clip(np.rint(sim_srgb * 255.0), 0, 255).astype(np.uint8)


def _project_box_to_pixels(
    box: dict, page_record: dict, pix_w: int, pix_h: int, pymupdf
) -> tuple[int, int, int, int]:
    rect = pymupdf.Rect(box["x0"], box["y0"], box["x1"], box["y1"]) * page_record["rotation_matrix"]
    sx = pix_w / max(1e-6, page_record["rendered_width"])
    sy = pix_h / max(1e-6, page_record["rendered_height"])
    px0 = max(0, min(pix_w, int(math.floor(rect.x0 * sx))))
    py0 = max(0, min(pix_h, int(math.floor(rect.y0 * sy))))
    px1 = max(0, min(pix_w, int(math.ceil(rect.x1 * sx))))
    py1 = max(0, min(pix_h, int(math.ceil(rect.y1 * sy))))
    return px0, py0, px1, py1


def _estimate_local_background(
    img_rgb,
    text_mask,
    px0: int,
    py0: int,
    px1: int,
    py1: int,
    dpi: int,
    np,
) -> tuple[tuple[float, float, float] | None, list[tuple[float, float, float]], bool, str | None]:
    """Sample narrow unmasked strips around a span; return (primary_bg, clean_strip_bgs, strips_disagree, indet_reason)."""
    h, w, _ = img_rgb.shape
    gap = max(1, round(dpi / 180.0))
    band = max(2, round(3.0 * dpi / 72.0))
    strip_coords = (
        (max(0, py0 - gap - band), max(0, py0 - gap), px0, px1),  # top
        (min(h, py1 + gap), min(h, py1 + gap + band), px0, px1),  # bottom
        (py0, py1, max(0, px0 - gap - band), max(0, px0 - gap)),  # left
        (py0, py1, min(w, px1 + gap), min(w, px1 + gap + band)),  # right
    )

    strip_estimates: list[tuple[tuple[float, float, float], float, float]] = []
    total_pixels = 0
    for y0, y1, x0, x1 in strip_coords:
        if y1 <= y0 or x1 <= x0:
            continue
        mask_slice = ~text_mask[y0:y1, x0:x1]
        count = int(np.count_nonzero(mask_slice))
        if count < 4:
            continue
        total_pixels += count
        pixels = img_rgb[y0:y1, x0:x1][mask_slice].astype(np.float64) / 255.0
        med = tuple(float(v) for v in np.median(pixels, axis=0))
        # Check within-strip luminance spread (IQR) so split/busy strips are detected.
        lums = 0.2126 * pixels[:, 0] + 0.7152 * pixels[:, 1] + 0.0722 * pixels[:, 2]
        iqr = float(np.percentile(lums, 75) - np.percentile(lums, 25))
        med_lum = _linear_luminance(_rgb_to_linear(med))
        strip_estimates.append((med, med_lum, iqr))

    if not strip_estimates or total_pixels < 8:
        return None, [], False, "insufficient unmasked background pixels around span"

    # Reject if every strip is internally busy/split (e.g. text straddling a sharp gradient/photo edge).
    clean_strips = [item for item in strip_estimates if item[2] <= 0.15]
    if not clean_strips:
        return None, [], True, "background strips are internally non-uniform"

    clean_bgs = [item[0] for item in clean_strips]

    # Check agreement across clean strips: find the largest agreeing cluster (lum spread <= 0.12).
    if len(clean_strips) == 1:
        if len(strip_estimates) >= 3:
            return None, clean_bgs, True, "surrounding strips materially disagree"
        return clean_strips[0][0], clean_bgs, len(strip_estimates) > 1, None

    best_cluster: list[tuple[tuple[float, float, float], float, float]] = []
    for anchor in clean_strips:
        cluster = [
            item
            for item in clean_strips
            if abs(item[1] - anchor[1]) <= 0.12
            and max(abs(item[0][c] - anchor[0][c]) for c in range(3)) <= 0.18
        ]
        if len(cluster) > len(best_cluster):
            best_cluster = cluster

    strips_disagree = len(best_cluster) < len(strip_estimates)

    # Require a strict majority of all sampled strips to agree for a uniform primary background.
    if len(best_cluster) * 2 <= len(strip_estimates):
        return None, clean_bgs, True, "background strips materially disagree across sides"

    bg = tuple(
        float(np.median([item[0][c] for item in best_cluster]))
        for c in range(3)
    )
    return bg, clean_bgs, strips_disagree, None


def inspect_page_contrast_and_cvd(
    page_record: dict,
    img_rgb,
    dpi: int,
    profile_name: str,
    pymupdf,
    np,
) -> tuple[list[dict], list[dict]]:
    """Measure local-background WCAG contrast and Machado CVD contrast per span."""
    h, w, _ = img_rgb.shape
    text_mask = np.zeros((h, w), dtype=bool)
    pad_px = max(1, round(dpi / 180.0))

    span_pixels: dict[int, tuple[int, int, int, int]] = {}
    for span in page_record["spans"]:
        # Skip spans completely outside the cropbox.
        if (
            span["x1"] <= 0.0
            or span["y1"] <= 0.0
            or span["x0"] >= page_record["width"]
            or span["y0"] >= page_record["height"]
        ):
            continue
        px0, py0, px1, py1 = _project_box_to_pixels(span, page_record, w, h, pymupdf)
        if px1 <= px0 or py1 <= py0:
            continue
        span_pixels[span["id"]] = (px0, py0, px1, py1)
        text_mask[
            max(0, py0 - pad_px) : min(h, py1 + pad_px),
            max(0, px0 - pad_px) : min(w, px1 + pad_px),
        ] = True

    issues: list[dict] = []
    indeterminate: list[dict] = []
    reported_keys: set[tuple] = set()

    for span in page_record["spans"]:
        coords = span_pixels.get(span["id"])
        if coords is None:
            continue
        px0, py0, px1, py1 = coords
        primary_bg, clean_bgs, strips_disagree, indet_reason = _estimate_local_background(
            img_rgb, text_mask, px0, py0, px1, py1, dpi, np
        )
        if primary_bg is None:
            indeterminate.append(
                {
                    "page": page_record["page"],
                    "text": span["text"],
                    "reason": indet_reason,
                }
            )
            if not clean_bgs:
                continue

        alpha = max(0.0, min(1.0, span["alpha"]))
        floor = wcag_contrast_floor(
            span["size"], span["is_bold"], profile_name, page_record["rendered_width"]
        )

        # Evaluate contrast against EVERY clean local strip (plus primary_bg) so a majority of dark strips
        # can never outvote a failing light strip on a split background.
        candidates = list(clean_bgs)
        if primary_bg is not None:
            candidates.append(primary_bg)

        worst_normal = None
        for cand_bg in candidates:
            cand_fg = tuple(
                alpha * span["color"][c] + (1.0 - alpha) * cand_bg[c]
                for c in range(3)
            )
            fg_lin = _rgb_to_linear(cand_fg)
            bg_lin = _rgb_to_linear(cand_bg)
            ratio = _contrast_from_linear(fg_lin, bg_lin)
            if worst_normal is None or ratio < worst_normal[0]:
                worst_normal = (ratio, cand_fg, cand_bg, fg_lin, bg_lin)

        assert worst_normal is not None
        normal_ratio, fg_rgb, bg_rgb, fg_lin, bg_lin = worst_normal
        fg_255 = [round(c * 255) for c in fg_rgb]
        bg_255 = [round(c * 255) for c in bg_rgb]

        if normal_ratio < floor:
            dedup_key = (span["line_id"], "low_grayscale_contrast", tuple(fg_255), tuple(bg_255))
            if dedup_key not in reported_keys:
                reported_keys.add(dedup_key)
                bg_gray = round(0.2126 * bg_rgb[0] + 0.7152 * bg_rgb[1] + 0.0722 * bg_rgb[2], 4)
                ink_gray = round(0.2126 * fg_rgb[0] + 0.7152 * fg_rgb[1] + 0.0722 * fg_rgb[2], 4)
                record = {
                    "severity": "warning",
                    "code": "low_grayscale_contrast",
                    "page": page_record["page"],
                    "text": span["text"],
                    "contrast_ratio": round(normal_ratio, 2),
                    "min_contrast_ratio": floor,
                    "background_gray": bg_gray,
                    "ink_gray": ink_gray,
                    "foreground_rgb": fg_255,
                    "background_rgb": bg_255,
                    "font_size_pt": round(span["size"], 2),
                    "large_text": floor <= 3.0,
                }
                if strips_disagree:
                    record["split_background"] = True
                issues.append(record)
            continue

        # Normal contrast passed on all strips: test Machado severity-1.0 protanopia and deuteranopia
        # across every sampled local background strip so a failing strip on a split background is never missed.
        worst_cvd = None
        for cand_bg in candidates:
            cand_fg = tuple(
                alpha * span["color"][c] + (1.0 - alpha) * cand_bg[c]
                for c in range(3)
            )
            c_fg_lin = _rgb_to_linear(cand_fg)
            c_bg_lin = _rgb_to_linear(cand_bg)
            c_normal = _contrast_from_linear(c_fg_lin, c_bg_lin)
            c_protan = _contrast_from_linear(
                _apply_matrix_linear(c_fg_lin, MACHADO_PROTAN_1_0),
                _apply_matrix_linear(c_bg_lin, MACHADO_PROTAN_1_0),
            )
            c_deutan = _contrast_from_linear(
                _apply_matrix_linear(c_fg_lin, MACHADO_DEUTAN_1_0),
                _apply_matrix_linear(c_bg_lin, MACHADO_DEUTAN_1_0),
            )
            c_failed = []
            if c_protan < floor:
                c_failed.append("protanopia")
            if c_deutan < floor:
                c_failed.append("deuteranopia")
            if c_failed:
                min_cvd = min(c_protan, c_deutan)
                if worst_cvd is None or min_cvd < worst_cvd[0]:
                    worst_cvd = (min_cvd, c_normal, c_protan, c_deutan, c_failed, cand_fg, cand_bg)

        if worst_cvd is not None:
            _, c_normal, protan_ratio, deutan_ratio, failed_sims, c_fg_rgb, c_bg_rgb = worst_cvd
            c_fg_255 = [round(c * 255) for c in c_fg_rgb]
            c_bg_255 = [round(c * 255) for c in c_bg_rgb]
            dedup_key = (
                span["line_id"],
                "cvd_low_contrast",
                tuple(c_fg_255),
                tuple(c_bg_255),
                tuple(failed_sims),
            )
            if dedup_key not in reported_keys:
                reported_keys.add(dedup_key)
                cvd_record = {
                    "severity": "warning",
                    "code": "cvd_low_contrast",
                    "page": page_record["page"],
                    "text": span["text"],
                    "failed_simulations": failed_sims,
                    "normal_contrast_ratio": round(c_normal, 2),
                    "protanopia_contrast_ratio": round(protan_ratio, 2),
                    "deuteranopia_contrast_ratio": round(deutan_ratio, 2),
                    "min_contrast_ratio": floor,
                    "foreground_rgb": c_fg_255,
                    "background_rgb": c_bg_255,
                }
                if strips_disagree:
                    cvd_record["split_background"] = True
                issues.append(cvd_record)
    return issues, indeterminate


def clear_generated_files(directory: Path, patterns: tuple[str, ...] = ("page-*.png",)) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for pattern in patterns:
        for path in directory.glob(pattern):
            if path.is_file():
                path.unlink()


def render_pages_and_inspect_contrast(
    doc,
    page_records: list[dict],
    pages_root: Path,
    dpi: int,
    profile_name: str,
    pymupdf,
    np,
) -> tuple[list, list[dict], list[dict]]:
    """Render color & grayscale PNGs via PyMuPDF Pixmaps and run local contrast + CVD checks."""
    color_dir = pages_root / "color"
    gray_dir = pages_root / "grayscale"
    clear_generated_files(color_dir, ("page-*.png",))
    clear_generated_files(gray_dir, ("page-*.png",))

    pad = max(1, len(str(len(doc))))
    rgb_arrays = []
    contrast_issues: list[dict] = []
    indeterminate_samples: list[dict] = []

    for index, (page, record) in enumerate(zip(doc, page_records), start=1):
        suffix = f"page-{index:0{pad}d}.png"
        pix_rgb = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csRGB, alpha=False)
        pix_rgb.save(str(color_dir / suffix))
        pix_gray = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False)
        pix_gray.save(str(gray_dir / suffix))

        rgb_arr = _pixmap_to_rgb_array(pix_rgb, np)
        rgb_arrays.append(rgb_arr)
        page_issues, page_indet = inspect_page_contrast_and_cvd(
            record, rgb_arr, dpi, profile_name, pymupdf, np
        )
        contrast_issues.extend(page_issues)
        indeterminate_samples.extend(page_indet)

    return rgb_arrays, contrast_issues, indeterminate_samples


def _tile_contact_sheet(thumbnails: list, columns: int, padding: int, np):
    if not thumbnails:
        return None
    cell_w = max(thumb.shape[1] for thumb in thumbnails)
    cell_h = max(thumb.shape[0] for thumb in thumbnails)
    n = len(thumbnails)
    cols = min(columns, n)
    rows = math.ceil(n / cols)
    canvas_w = cols * cell_w + (cols + 1) * padding
    canvas_h = rows * cell_h + (rows + 1) * padding
    canvas = np.full((canvas_h, canvas_w, 3), 240, dtype=np.uint8)
    for idx, thumb in enumerate(thumbnails):
        r, c = divmod(idx, cols)
        y = padding + r * (cell_h + padding) + (cell_h - thumb.shape[0]) // 2
        x = padding + c * (cell_w + padding) + (cell_w - thumb.shape[1]) // 2
        canvas[y : y + thumb.shape[0], x : x + thumb.shape[1]] = thumb
    return canvas


def build_contact_sheets(doc, output_dir: Path, pymupdf, np) -> dict[str, str]:
    """Generate normal, protanopia, and deuteranopia contact sheets with PyMuPDF + NumPy."""
    clear_generated_files(
        output_dir,
        ("contact-sheet.png", "contact-sheet-protanopia.png", "contact-sheet-deuteranopia.png"),
    )
    if len(doc) == 0:
        return {}
    thumbs = []
    for page in doc:
        scale = 320.0 / max(1.0, float(page.rect.width))
        pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csRGB, alpha=False)
        thumbs.append(_pixmap_to_rgb_array(pix, np))

    outputs: dict[str, str] = {}
    variants = (
        ("normal", "contact-sheet.png", None),
        ("protanopia", "contact-sheet-protanopia.png", MACHADO_PROTAN_1_0),
        ("deuteranopia", "contact-sheet-deuteranopia.png", MACHADO_DEUTAN_1_0),
    )
    for key, filename, matrix in variants:
        variant_thumbs = (
            thumbs if matrix is None else [_transform_image_cvd(t, matrix, np) for t in thumbs]
        )
        sheet = _tile_contact_sheet(variant_thumbs, columns=4, padding=8, np=np)
        out_path = output_dir / filename
        _rgb_array_to_pixmap(sheet, pymupdf, np).save(str(out_path))
        outputs[key] = str(out_path)
    return outputs


def _render_diff_overlay(base_rgb, changed_mask, np):
    """Render unchanged pixels as muted grayscale (R==G==B) and changed pixels in pure red."""
    gray = (
        0.299 * base_rgb[:, :, 0].astype(np.float32)
        + 0.587 * base_rgb[:, :, 1].astype(np.float32)
        + 0.114 * base_rgb[:, :, 2].astype(np.float32)
    )
    muted = np.clip(np.rint(128.0 + 0.5 * gray), 0, 255).astype(np.uint8)
    overlay = np.stack((muted, muted, muted), axis=2)
    overlay[changed_mask] = (255, 0, 0)
    return overlay


def run_visual_diff(
    curr_arrays: list,
    curr_page_sizes: list[tuple[float, float]],
    previous_pdf: Path,
    output_dir: Path,
    dpi: int,
    pymupdf,
    np,
) -> dict:
    """Compare current PDF pages against a previous PDF and emit red overlays under diff/."""
    if not previous_pdf.is_file() or not previous_pdf.stat().st_size:
        raise RuntimeError(f"previous PDF for --diff-against is missing or empty: {previous_pdf}")
    prev_doc = _open_pdf_document(previous_pdf, pymupdf, label="previous PDF")

    try:
        prev_page_sizes = [(float(page.rect.width), float(page.rect.height)) for page in prev_doc]
        prev_arrays = [
            _pixmap_to_rgb_array(
                page.get_pixmap(dpi=dpi, colorspace=pymupdf.csRGB, alpha=False), np
            )
            for page in prev_doc
        ]
    finally:
        prev_doc.close()

    diff_dir = output_dir / "diff"
    clear_generated_files(diff_dir, ("page-*.png",))

    max_pages = max(len(curr_arrays), len(prev_arrays))
    pad = max(1, len(str(max(1, max_pages))))
    changed_pages: list[int] = []
    page_entries: list[dict] = []

    for idx in range(max_pages):
        page_num = idx + 1
        has_curr = idx < len(curr_arrays)
        has_prev = idx < len(prev_arrays)
        curr = curr_arrays[idx] if has_curr else None
        prev = prev_arrays[idx] if has_prev else None
        curr_pt = curr_page_sizes[idx] if has_curr else None
        prev_pt = prev_page_sizes[idx] if has_prev else None
        curr_dims = [int(curr.shape[1]), int(curr.shape[0])] if curr is not None else None
        prev_dims = [int(prev.shape[1]), int(prev.shape[0])] if prev is not None else None
        overlay_path: Path | None = None

        if curr is not None and prev is not None:
            assert curr_pt is not None and prev_pt is not None
            size_tol_pt = 1e-3
            width_resized = abs(curr_pt[0] - prev_pt[0]) > size_tol_pt
            height_resized = abs(curr_pt[1] - prev_pt[1]) > size_tol_pt
            physical_resized = width_resized or height_resized
            if curr.shape == prev.shape and not physical_resized:
                changed_mask = np.any(curr != prev, axis=2)
                changed_pixels = int(np.count_nonzero(changed_mask))
                if changed_pixels == 0:
                    status = "unchanged"
                else:
                    status = "changed"
                    changed_pages.append(page_num)
                    overlay = _render_diff_overlay(curr, changed_mask, np)
                    overlay_path = diff_dir / f"page-{page_num:0{pad}d}.png"
                    _rgb_array_to_pixmap(overlay, pymupdf, np).save(str(overlay_path))
            else:
                status = "resized"
                changed_pages.append(page_num)
                h = max(curr.shape[0], prev.shape[0])
                w = max(curr.shape[1], prev.shape[1])
                canvas_c = np.full((h, w, 3), 255, dtype=np.uint8)
                canvas_p = np.full((h, w, 3), 255, dtype=np.uint8)
                cov_c = np.zeros((h, w), dtype=bool)
                cov_p = np.zeros((h, w), dtype=bool)
                canvas_c[: curr.shape[0], : curr.shape[1]] = curr
                canvas_p[: prev.shape[0], : prev.shape[1]] = prev
                cov_c[: curr.shape[0], : curr.shape[1]] = True
                cov_p[: prev.shape[0], : prev.shape[1]] = True
                changed_mask = (cov_c != cov_p) | (cov_c & cov_p & np.any(canvas_c != canvas_p, axis=2))
                if physical_resized:
                    # Highlight changed physical edge(s) in red even when raster shapes match or content also changed.
                    if width_resized and curr.shape[1] == prev.shape[1] and w > 0:
                        changed_mask[:, w - 1] = True
                    if height_resized and curr.shape[0] == prev.shape[0] and h > 0:
                        changed_mask[h - 1, :] = True
                changed_pixels = int(np.count_nonzero(changed_mask))
                base = np.where(cov_c[:, :, None], canvas_c, canvas_p)
                overlay = _render_diff_overlay(base, changed_mask, np)
                overlay_path = diff_dir / f"page-{page_num:0{pad}d}.png"
                _rgb_array_to_pixmap(overlay, pymupdf, np).save(str(overlay_path))
        elif curr is not None:
            status = "added"
            changed_pages.append(page_num)
            changed_pixels = int(curr.shape[0] * curr.shape[1])
            overlay = _render_diff_overlay(curr, np.ones(curr.shape[:2], dtype=bool), np)
            overlay_path = diff_dir / f"page-{page_num:0{pad}d}.png"
            _rgb_array_to_pixmap(overlay, pymupdf, np).save(str(overlay_path))
        else:
            assert prev is not None
            status = "removed"
            changed_pages.append(page_num)
            changed_pixels = int(prev.shape[0] * prev.shape[1])
            overlay = _render_diff_overlay(prev, np.ones(prev.shape[:2], dtype=bool), np)
            overlay_path = diff_dir / f"page-{page_num:0{pad}d}.png"
            _rgb_array_to_pixmap(overlay, pymupdf, np).save(str(overlay_path))

        page_entries.append(
            {
                "page": page_num,
                "status": status,
                "current_dimensions": curr_dims,
                "previous_dimensions": prev_dims,
                "current_page_size_pt": [round(curr_pt[0], 2), round(curr_pt[1], 2)] if curr_pt is not None else None,
                "previous_page_size_pt": [round(prev_pt[0], 2), round(prev_pt[1], 2)] if prev_pt is not None else None,
                "changed_pixels": changed_pixels,
                "overlay": str(overlay_path) if overlay_path else None,
            }
        )

    return {
        "previous_pdf": str(previous_pdf.resolve()),
        "previous_page_count": len(prev_arrays),
        "current_page_count": len(curr_arrays),
        "changed_pages": changed_pages,
        "pages": page_entries,
    }


# ---------------------------------------------------------------------------
# Source-only LaTeX table linter (--tex mode, stdlib-only)
# ---------------------------------------------------------------------------


def lint_tables(path: Path) -> list[str]:
    """Inspect simple tabular/longtable sources; complex TeX needs visual review."""
    source = re.sub(r"(?<!\\)%[^\n]*", "", path.read_text())
    findings = []
    # shortcut: nested column modifiers and generated rows require manual review.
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
            remaining = remaining[part.end() :]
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
                if (
                    index < len(columns)
                    and columns[index].startswith("p{")
                    and re.fullmatch(r"\$?\s*[-+−]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?\s*\$?", value)
                ):
                    findings.append(
                        f"{path}:{line}: numeric p{{}} cell; use an aligned S or right-aligned column"
                    )
    return findings


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path, nargs="?")
    parser.add_argument("--tex", type=Path, nargs="+", help="lint table sources instead of a PDF")
    parser.add_argument("--profile", choices=PROFILES)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--dpi", type=int, default=180)
    parser.add_argument("--contact-sheet", action="store_true")
    parser.add_argument("--warnings-as-errors", action="store_true")
    parser.add_argument(
        "--results-pages",
        type=str,
        default=None,
        help="comma-separated one-based page numbers/ranges (e.g. 3,5-7) for Beamer/Touying results-slide checks",
    )
    parser.add_argument("--log", type=Path, default=None, help="optional TeX build .log to parse")
    parser.add_argument(
        "--max-overfull-pt",
        type=float,
        default=2.0,
        help="strictly greater overfull hbox/vbox magnitude (pt) triggers a warning (default: 2.0)",
    )
    parser.add_argument(
        "--diff-against",
        type=Path,
        default=None,
        help="previous PDF to compare page-by-page against",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    arguments = parser.parse_args(argv)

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
    if arguments.max_overfull_pt < 0:
        parser.error("--max-overfull-pt must be non-negative")

    try:
        pymupdf, np = load_pdf_backend()
        doc = _open_pdf_document(arguments.pdf, pymupdf, label="PDF")

        try:
            if len(doc) == 0:
                raise RuntimeError("PDF contains no pages")

            results_pages: set[int] | None = None
            if arguments.results_pages is not None:
                try:
                    results_pages = parse_page_ranges(arguments.results_pages, len(doc))
                except ValueError as exc:
                    raise RuntimeError(f"invalid --results-pages: {exc}") from exc

            check_type3_fonts(doc)

            page_records = [
                extract_page_record(page, page_num, pymupdf)
                for page_num, page in enumerate(doc, start=1)
            ]

            # Assign slide chrome BEFORE body geometry checks so body text cannot exempt itself.
            assign_slide_chrome(page_records, arguments.profile)

            # Detect tables after chrome edges are known (needed for figure-label proximity and G13).
            for page, record in zip(doc, page_records):
                record["tables"] = _extract_tables(
                    page,
                    chrome_y_top=record["chrome_top_edge"] or 0.0,
                    chrome_y_bottom=record["chrome_bottom_edge"],
                    rot_tuple=record["rot_tuple"],
                )

            issues: list[dict] = []
            for record in page_records:
                attached_pairs = detect_attached_scripts(record["spans"], arguments.profile)
                issues.extend(inspect_page_text_and_edges(record, arguments.profile, attached_pairs))
                issues.extend(inspect_graphic_clearance(record, arguments.profile))
                issues.extend(inspect_font_size_floors(record, arguments.profile))

            issues.extend(inspect_embedded_images(page_records, arguments.profile))

            slide_metrics: list[dict] | None = None
            if PROFILES[arguments.profile].get("deck"):
                deck_issues, slide_metrics = inspect_deck(page_records, results_pages, arguments.profile)
                issues.extend(deck_issues)

            log_summary: dict | None = None
            if arguments.log is not None:
                log_issues = parse_tex_log(arguments.log, max_overfull_pt=arguments.max_overfull_pt)
                issues.extend(log_issues)
                log_summary = {
                    "path": str(arguments.log.resolve()),
                    "max_overfull_pt": arguments.max_overfull_pt,
                    "finding_count": len(log_issues),
                }

            rgb_arrays, contrast_issues, indeterminate_samples = render_pages_and_inspect_contrast(
                doc,
                page_records,
                arguments.output_dir / "pages",
                arguments.dpi,
                arguments.profile,
                pymupdf,
                np,
            )
            issues.extend(contrast_issues)

            contact_sheets: dict[str, str] | None = None
            if arguments.contact_sheet:
                contact_sheets = build_contact_sheets(doc, arguments.output_dir, pymupdf, np)

            diff_manifest: dict | None = None
            if arguments.diff_against is not None:
                curr_page_sizes = [
                    (record["rendered_width"], record["rendered_height"])
                    for record in page_records
                ]
                diff_manifest = run_visual_diff(
                    rgb_arrays,
                    curr_page_sizes,
                    arguments.diff_against,
                    arguments.output_dir,
                    arguments.dpi,
                    pymupdf,
                    np,
                )
        finally:
            doc.close()
    except (OSError, RuntimeError, ValueError) as error:
        print(f"visual QA failed: {error}", file=sys.stderr)
        return 2

    has_error = any(issue["severity"] == "error" for issue in issues)
    has_warning = any(issue["severity"] == "warning" for issue in issues)
    status = "fail" if has_error or (arguments.warnings_as_errors and has_warning) else "review"
    report: dict = {
        "pdf": str(arguments.pdf.resolve()),
        "profile": arguments.profile,
        "dpi": arguments.dpi,
        "page_count": len(page_records),
        "status": status,
        "issues": issues,
        "manual_review_required": True,
    }
    if slide_metrics is not None:
        report["slides"] = slide_metrics
    if log_summary is not None:
        report["log"] = log_summary
    if indeterminate_samples:
        report["contrast"] = {
            "indeterminate_count": len(indeterminate_samples),
            "indeterminate_samples": indeterminate_samples,
        }
    if contact_sheets is not None:
        report["contact_sheets"] = contact_sheets
    if diff_manifest is not None:
        report["diff"] = diff_manifest

    arguments.output_dir.mkdir(parents=True, exist_ok=True)
    (arguments.output_dir / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"{status}: {len(page_records)} pages, {len(issues)} automated finding(s)")
    return 1 if status == "fail" else 0


if __name__ == "__main__":
    raise SystemExit(main())
