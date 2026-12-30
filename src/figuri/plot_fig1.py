"""Figura 1: bare grupate (medie), bare de eroare (SD) si puncte individuale."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import matplotlib as mpl
import numpy as np
from matplotlib import font_manager
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from scipy.stats import probplot

from .describe import EXPERIMENTS, condition_order
from .resources import resource

FONT = "Liberation Sans"  # aceleasi dimensiuni ca Arial; livrat cu aplicatia pentru rezultate identice
for _name in ("Regular", "Bold", "Italic"):
    font_manager.fontManager.addfont(str(resource(f"LiberationSans-{_name}.ttf")))

COLORS = {"Dark": "#9a9a9a", "Red": "#cf3a33", "Green": "#5aa873", "Yellow": "#e6b422", "Blue": "#2f62c9"}
EXTRA_COLORS = ["#8a5aa8", "#b5651d", "#3a9a9a", "#5c5c5c"]
HATCHES = ["", "///", "...", "\\\\\\", "xxx", "---", "+++", "ooo", "**"]
INK, GRID = "#1a1a1a", "#dddddd"

STYLE = {
    "font.family": FONT, "font.size": 8, "axes.linewidth": 0.7, "svg.fonttype": "none", "svg.hashsalt": "figuri-od600",
    "pdf.fonttype": 42, "hatch.linewidth": 0.5, "xtick.major.width": 0.7, "ytick.major.width": 0.7,
}


@dataclass
class FigureOptions:
    title: str = ""
    x_label: str = "Time (h)"
    y_label: str = "Relative growth (% of initial OD₆₀₀)"
    width_mm: float = 170
    height_mm: float = 95
    show_points: bool = True
    textures: bool = False


def colors_for(conditions) -> dict[str, str]:
    extra = iter(EXTRA_COLORS * (1 + len(conditions) // len(EXTRA_COLORS)))
    return {c: COLORS.get(c) or next(extra) for c in conditions}


def build(analysis, options: FigureOptions) -> Figure:
    with mpl.rc_context(STYLE):
        return _build(analysis, options)


def _build(analysis, o: FigureOptions) -> Figure:
    summary = analysis.summary
    conditions = condition_order(summary["wavelength"])
    times = sorted(summary["time_h"].unique())
    colors = colors_for(conditions)
    fig = Figure(figsize=(o.width_mm / 25.4, o.height_mm / 25.4), layout="constrained")
    FigureCanvasAgg(fig)
    ax = fig.add_subplot()
    slot = 0.84 / len(conditions)
    dots = analysis.experiment_means if analysis.error_kind == EXPERIMENTS else analysis.points

    for i, condition in enumerate(conditions):
        rows = summary[summary["wavelength"] == condition]
        x = np.array([times.index(t) for t in rows["time_h"]]) + (i - (len(conditions) - 1) / 2) * slot
        hatch = HATCHES[i % len(HATCHES)] if o.textures else None
        ax.bar(x, rows["medie"], width=slot * 0.9, color=colors[condition], label=condition, hatch=hatch,
               edgecolor="white" if o.textures else colors[condition], linewidth=0, zorder=2)
        has_sd = rows["sd"].notna().to_numpy()
        if has_sd.any():
            ax.errorbar(x[has_sd], rows["medie"][has_sd], yerr=rows["sd"][has_sd], fmt="none", ecolor=INK,
                        elinewidth=0.8, capsize=2, capthick=0.8, zorder=4)
        if o.show_points:
            for center, time in zip(x, rows["time_h"]):
                y = dots.loc[(dots["wavelength"] == condition) & (dots["time_h"] == time), "crestere_pct"]
                spread = np.linspace(-0.26, 0.26, len(y)) * slot if len(y) > 1 else [0]
                ax.scatter(center + spread, y, s=9, facecolor="white", edgecolor=INK, linewidth=0.6, zorder=5, gid="puncte")

    ax.set_xticks(range(len(times)), [f"{t:g}" for t in times])
    ax.set_xlabel(o.x_label)
    ax.set_ylabel(o.y_label)
    if o.title:
        ax.set_title(o.title, fontsize=9, fontweight="bold", loc="left")
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(axis="x", length=0)
    ax.grid(axis="y", color=GRID, linewidth=0.5, zorder=0)
    ax.set_axisbelow(True)
    if (summary["medie"] < 0).any():
        ax.axhline(0, color=INK, linewidth=0.7)
    else:
        ax.set_ylim(bottom=min(0, ax.get_ylim()[0]) if (dots["crestere_pct"] < 0).any() else 0)
    fig.legend(*ax.get_legend_handles_labels(), loc="outside right upper", frameon=False, handlelength=1, handleheight=1)
    if analysis.synthetic:
        fig.text(0.5, 0.5, "SYNTHETIC DATA – NOT RESULTS", ha="center", va="center", fontsize=18, color="#b00020",
                 alpha=0.35, rotation=18, zorder=10)
    return fig


def diagnostic(stats) -> Figure:
    """Reziduurile modelului: imprastiere fata de valorile estimate si grafic Q-Q."""
    with mpl.rc_context(STYLE):
        fig = Figure(figsize=(170 / 25.4, 75 / 25.4), layout="constrained")
        FigureCanvasAgg(fig)
        left, right = fig.subplots(1, 2)
        left.axhline(0, color=GRID, linewidth=0.8)
        left.scatter(stats.fitted, stats.residuals, s=10, color="#2f62c9")
        left.set(xlabel="Valoare estimată, ln(creștere %)", ylabel="Reziduu", title="Reziduuri")
        (theory, ordered), (slope, intercept, _) = probplot(stats.residuals)
        right.plot(theory, intercept + slope * theory, color=INK, linewidth=0.8)
        right.scatter(theory, ordered, s=10, color="#2f62c9")
        right.set(xlabel="Cuantile normale", ylabel="Reziduu", title="Q-Q normal")
        for ax in (left, right):
            ax.spines[["top", "right"]].set_visible(False)
        return fig


def export(fig: Figure, folder: Path, stem: str = "figura1") -> None:
    with mpl.rc_context(STYLE):
        fig.savefig(folder / f"{stem}.png", dpi=600, facecolor="white", metadata={"Software": None})
        fig.savefig(folder / f"{stem}.pdf", metadata={"CreationDate": None})
        svg = folder / f"{stem}.svg"
        fig.savefig(svg, metadata={"Date": None})
    # Arial este disponibil in Illustrator/PowerPoint si are aceleasi dimensiuni
    text = svg.read_text(encoding="utf-8").replace(f"'{FONT}'", f"Arial, '{FONT}'")
    svg.write_text(text, encoding="utf-8", newline="\n")
