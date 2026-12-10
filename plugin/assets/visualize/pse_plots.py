"""Copyable Matplotlib helpers for PSE figures (Matplotlib and stdlib only).

Chart functions draw into caller-owned axes and return those axes. Callers
supply retained values, axis labels, and units. Importing this module makes no
global rcParams changes and runs no external commands.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
import math
from pathlib import Path
import shutil
import subprocess
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from matplotlib.axes import Axes
    from matplotlib.figure import Figure


LATIN_MODERN_FACES = (
    "lmroman10-regular.otf",
    "lmroman10-italic.otf",
    "lmroman10-bold.otf",
    "lmroman10-bolditalic.otf",
)

_TOTAL_COLOR = "#0072B2"
_INCREASE_COLOR = "#D55E00"
_SAVING_FILL = "#D6EFE7"
_SAVING_EDGE = "#007A59"
_SPAN_FILL = "#DCE3E8"
_SPAN_EDGE = "#525C64"
_BASELINE_COLOR = "#202830"
_REFERENCE_COLOR = "#009E73"
_REGIME_COLORS = ("#56B4E9", "#E69F00", "#CC79A7", "#009E73")

# Ordered style files per placement: the project base first, then its overlay.
STYLE_PRESETS = {
    "article": ("pse.mplstyle",),
    "beamer": ("pse.mplstyle", "pse-beamer.mplstyle"),
    "deck": ("pse.mplstyle", "pse-deck.mplstyle"),
    "serif": ("pse.mplstyle", "pse-serif.mplstyle"),
}


def _check_finite(value: float, name: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite, got {value!r}")
    return number


def style_paths(styles_dir: str | Path, preset: str = "article") -> list[Path]:
    """Return the ordered style files for a placement preset from the project's style directory.

    Pass the result to ``plt.style.context``. Resolve ``styles_dir`` from the rendering script or project
    root, never the current working directory.
    """
    if preset not in STYLE_PRESETS:
        raise ValueError(f"unknown style preset {preset!r}; choose one of {sorted(STYLE_PRESETS)}")
    paths = [Path(styles_dir) / name for name in STYLE_PRESETS[preset]]
    missing = [str(path) for path in paths if not path.is_file()]
    if missing:
        raise FileNotFoundError(f"style preset {preset!r} needs missing files: {missing}")
    return paths


def register_latin_modern() -> bool:
    """Locate Latin Modern Roman OTF faces with kpsewhich and register them for this process.

    Returns True when Matplotlib can resolve Latin Modern Roman without falling
    back to the default font (otherwise pse-serif.mplstyle falls back to DejaVu Serif).
    """
    from matplotlib import font_manager

    kpsewhich = shutil.which("kpsewhich")
    if kpsewhich:
        registered = {Path(entry.fname).resolve() for entry in font_manager.fontManager.ttflist if entry.fname}
        for face in LATIN_MODERN_FACES:
            run = subprocess.run([kpsewhich, face], capture_output=True, text=True, check=False)
            if run.returncode == 0 and run.stdout.strip():
                font_path = Path(run.stdout.strip()).resolve()
                if font_path.is_file() and font_path not in registered:
                    font_manager.fontManager.addfont(str(font_path))
                    registered.add(font_path)

    props = font_manager.FontProperties(family="Latin Modern Roman")
    try:
        font_manager.findfont(props, fallback_to_default=False)
    except ValueError:
        return False
    return True


def cost_bridge(
    ax: Axes,
    base: float,
    changes: Sequence[tuple[str, float]],
    *,
    start_label: str = "Base",
    end_label: str = "Total",
) -> Axes:
    """Draw a cost-bridge waterfall from base through signed deltas to the closing total."""
    running = _check_finite(base, "base")
    parsed_changes: list[tuple[str, float]] = []
    for label, delta in changes:
        if not isinstance(label, str) or not label.strip():
            raise ValueError("each change requires a nonblank label")
        parsed_changes.append((label, _check_finite(delta, f"delta for {label}")))

    bar_width = 0.56
    positions = list(range(len(parsed_changes) + 2))
    labels = [start_label, *[label for label, _ in parsed_changes], end_label]

    # Base bar from zero.
    ax.bar(
        0,
        running,
        width=bar_width,
        color=_TOTAL_COLOR,
        edgecolor=_BASELINE_COLOR,
        linewidth=0.8,
        zorder=3,
    )

    seen_increase = False
    seen_saving = False
    for index, (_, delta) in enumerate(parsed_changes, start=1):
        ax.plot(
            [index - 1 + bar_width / 2, index - bar_width / 2],
            [running, running],
            color=_SPAN_EDGE,
            linestyle=":",
            marker="None",
            linewidth=0.9,
            zorder=2,
        )
        next_level = running + delta
        bottom = min(running, next_level)
        height = abs(delta)
        if delta >= 0:
            bar_label = "Increase" if not seen_increase else "_nolegend_"
            seen_increase = True
            ax.bar(
                index,
                height,
                bottom=bottom,
                width=bar_width,
                color=_INCREASE_COLOR,
                edgecolor=_BASELINE_COLOR,
                linewidth=0.8,
                label=bar_label,
                zorder=3,
            )
        else:
            bar_label = "Saving" if not seen_saving else "_nolegend_"
            seen_saving = True
            ax.bar(
                index,
                height,
                bottom=bottom,
                width=bar_width,
                color=_SAVING_FILL,
                edgecolor=_SAVING_EDGE,
                hatch="///",
                linewidth=0.9,
                label=bar_label,
                zorder=3,
            )
        running = next_level

    total_index = len(parsed_changes) + 1
    ax.plot(
        [total_index - 1 + bar_width / 2, total_index - bar_width / 2],
        [running, running],
        color=_SPAN_EDGE,
        linestyle=":",
        marker="None",
        linewidth=0.9,
        zorder=2,
    )
    ax.bar(
        total_index,
        running,
        width=bar_width,
        color=_TOTAL_COLOR,
        edgecolor=_BASELINE_COLOR,
        linewidth=0.8,
        zorder=3,
    )

    ax.axhline(0.0, color=_BASELINE_COLOR, linewidth=0.8, zorder=1)
    ax.set_xticks(positions)
    ax.set_xticklabels(labels)
    if seen_increase or seen_saving:
        ax.legend(loc="best")
    return ax


def tornado(
    ax: Axes,
    cases: Sequence[tuple[str, float, float]],
    *,
    baseline: float,
    regimes: Sequence[tuple[str, float, float]] = (),
) -> Axes:
    """Draw a horizontal tornado sensitivity chart sorted by decreasing range."""
    if not cases:
        raise ValueError("tornado requires at least one (label, low_case_result, high_case_result) entry")
    base_value = _check_finite(baseline, "baseline")

    parsed_cases: list[tuple[str, float, float]] = []
    for label, low_result, high_result in cases:
        if not isinstance(label, str) or not label.strip():
            raise ValueError("each tornado case requires a nonblank label")
        parsed_cases.append((
            label,
            _check_finite(low_result, f"low_case_result for {label}"),
            _check_finite(high_result, f"high_case_result for {label}"),
        ))

    # Python's Timsort preserves source order for ties.
    ordered = sorted(parsed_cases, key=lambda entry: -abs(entry[2] - entry[1]))

    for idx, (regime_label, lower, upper) in enumerate(regimes):
        lo = _check_finite(lower, f"lower bound for regime {regime_label}")
        hi = _check_finite(upper, f"upper bound for regime {regime_label}")
        if lo > hi:
            raise ValueError(f"regime {regime_label!r} requires lower <= upper, got ({lo}, {hi})")
        color = _REGIME_COLORS[idx % len(_REGIME_COLORS)]
        ax.axvspan(lo, hi, color=color, alpha=0.14, zorder=0)
        ax.axvline(lo, color=color, linestyle=":", linewidth=0.8, alpha=0.7, zorder=1)
        ax.axvline(hi, color=color, linestyle=":", linewidth=0.8, alpha=0.7, zorder=1)
        ax.text(
            0.5 * (lo + hi),
            1.01,
            regime_label,
            transform=ax.get_xaxis_transform(),
            ha="center",
            va="bottom",
            fontsize="small",
        )

    ax.axvline(base_value, color=_BASELINE_COLOR, linestyle="--", linewidth=1.1, label="Baseline", zorder=2)

    y_positions = list(range(len(ordered)))
    for y, (_, low_val, high_val) in zip(y_positions, ordered):
        left = min(low_val, high_val)
        width = abs(high_val - low_val)
        bars = ax.barh(
            y,
            width,
            left=left,
            height=0.42,
            color=_SPAN_FILL,
            edgecolor=_SPAN_EDGE,
            linewidth=0.8,
            zorder=3,
        )
        # Clear barh sticky x-edges so x-margins pad both left and right endpoint markers.
        for bar in bars:
            bar.sticky_edges.x.clear()

    low_values = [entry[1] for entry in ordered]
    high_values = [entry[2] for entry in ordered]
    ax.plot(
        low_values,
        y_positions,
        linestyle="None",
        marker="o",
        color=_TOTAL_COLOR,
        markerfacecolor=_TOTAL_COLOR,
        markeredgecolor=_TOTAL_COLOR,
        clip_on=False,
        label="Low case",
        zorder=4,
    )
    ax.plot(
        high_values,
        y_positions,
        linestyle="None",
        marker="s",
        color=_INCREASE_COLOR,
        markerfacecolor="white",
        markeredgecolor=_INCREASE_COLOR,
        markeredgewidth=1.4,
        clip_on=False,
        label="High case",
        zorder=4,
    )

    ax.set_yticks(y_positions)
    ax.set_yticklabels([entry[0] for entry in ordered])
    if not ax.yaxis_inverted():
        ax.invert_yaxis()
    ax.margins(x=0.08)
    ax.legend(loc="best")
    return ax


def gallery_pages(
    items: Sequence[Any],
    draw_panel: Callable[[Axes, Any], Any],
    *,
    rows: int = 2,
    cols: int = 2,
    figsize: tuple[float, float] | None = None,
) -> Iterator[Figure]:
    """Yield paginated grid figures in input order, hiding unused axes on the last page."""
    if rows < 1 or cols < 1:
        raise ValueError("rows and cols must be positive integers")
    import matplotlib.pyplot as plt

    per_page = rows * cols
    for start in range(0, len(items), per_page):
        chunk = items[start : start + per_page]
        fig, grid = plt.subplots(rows, cols, figsize=figsize, squeeze=False)
        flat_axes = list(grid.flat)
        for ax, item in zip(flat_axes, chunk):
            draw_panel(ax, item)
        for unused in flat_axes[len(chunk) :]:
            unused.set_visible(False)
        yield fig


def benchmark_comparison(
    ax: Axes,
    cases: Sequence[tuple[str, float, float | None, float | None]],
    *,
    reference: tuple[str, float] | None = None,
) -> Axes:
    """Plot categorical benchmark points with optional absolute intervals and one reference line."""
    if not cases:
        raise ValueError("benchmark_comparison requires at least one (label, value, lower, upper) entry")

    labels: list[str] = []
    values: list[float] = []
    interval_indices: list[int] = []
    interval_lows: list[float] = []
    interval_highs: list[float] = []

    for idx, (label, value, lower, upper) in enumerate(cases):
        if not isinstance(label, str) or not label.strip():
            raise ValueError("each benchmark case requires a nonblank label")
        val = _check_finite(value, f"value for {label}")
        if (lower is None) != (upper is None):
            raise ValueError(f"benchmark interval for {label!r} must specify both lower and upper or both None")
        if lower is not None and upper is not None:
            lo = _check_finite(lower, f"lower bound for {label}")
            hi = _check_finite(upper, f"upper bound for {label}")
            if lo > hi:
                raise ValueError(f"benchmark interval for {label!r} requires lower <= upper, got ({lo}, {hi})")
            interval_indices.append(idx)
            interval_lows.append(lo)
            interval_highs.append(hi)
        labels.append(label)
        values.append(val)

    y_positions = list(range(len(labels)))
    if reference is not None:
        ref_label, ref_value = reference
        if not isinstance(ref_label, str) or not ref_label.strip():
            raise ValueError("reference label must be a nonblank string")
        ref_num = _check_finite(ref_value, "reference value")
        ax.axvline(ref_num, color=_REFERENCE_COLOR, linestyle="--", linewidth=1.3, label=ref_label, zorder=2)

    if interval_indices:
        # Draw exact [lo, hi] segments and caps directly to avoid midpoint cancellation on wide log ranges.
        ax.hlines(
            interval_indices,
            interval_lows,
            interval_highs,
            colors=_TOTAL_COLOR,
            linewidth=1.2,
            zorder=2.5,
        )
        for cap_xs in (interval_lows, interval_highs):
            ax.plot(
                cap_xs,
                interval_indices,
                linestyle="None",
                marker="|",
                markersize=6,
                color=_TOTAL_COLOR,
                zorder=2.5,
            )
    ax.plot(
        values,
        y_positions,
        linestyle="None",
        marker="o",
        color=_TOTAL_COLOR,
        markerfacecolor=_TOTAL_COLOR,
        zorder=3,
    )

    ax.set_yticks(y_positions)
    ax.set_yticklabels(labels)
    if not ax.yaxis_inverted():
        ax.invert_yaxis()
    if reference is not None:
        ax.legend(loc="best")
    return ax
