"""Render the six saved FM42 triplets. No model, reference or engine access."""
import json
import math
import sys
from pathlib import Path

import matplotlib as mpl
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure


INK, MUTED, RULE = "#152D42", "#506579", "#D9E1E7"
ARMS = {
    "A": ("s", "#C34A15", "Automatic"),
    "S": ("^", "#725595", "Forced streaming"),
    "C": ("o", "#007665", "Forced contraction"),
}


def scale(values):
    """Give every panel the same linear, zero-based time scale."""
    target = 1.05 * max(values, default=1) / 5
    power = 10 ** math.floor(math.log10(target))
    step = next(k * power for k in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10)
                if k * power >= target)
    return [i * step for i in range(1 + math.ceil(5 * target / step))]


def render(pairs, output):
    data = {(p["scope"], p["repetition"]): p for p in pairs}
    assert len(data) == len(pairs) == 6
    ticks = scale([p[clock][arm] for p in pairs for clock in ("API", "owned")
                   for arm in ARMS if p[clock][arm] is not None and p[clock][arm] > 0])
    fig = Figure(figsize=(14, 8), dpi=160, facecolor="white")
    FigureCanvasAgg(fig)
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 1400), ylim=(800, 0))
    ax.set_axis_off()

    def text(x, y, value, size=11, color=INK, bold=False, align="left"):
        ax.text(x, y, value, fontsize=size, color=color, fontfamily="DejaVu Sans",
                fontweight="bold" if bold else "normal", va="center", ha=align)

    def line(x0, y0, x1, y1, color=RULE, width=.8):
        ax.plot([x0, x1], [y0, y1], lw=width, color=color, solid_capstyle="butt")

    def point(x, y, arm):
        marker, color, _ = ARMS[arm]
        ax.plot(x, y, marker=marker, markersize=9 if arm == "S" else 8,
                markerfacecolor=color, markeredgecolor="white", markeredgewidth=.85,
                linestyle="none", zorder=5)

    text(42, 34, "FM42     /     EXPOSED CONFIRMATION", 10, ARMS["C"][1], True)
    text(1358, 34, "B22-P3-K8   ·   44 binary variables   ·   363 cross edges", 10, MUTED,
         align="right")
    text(42, 78, "Automatic selection versus forced routes", 23, bold=True)
    for x, arm in zip((49, 252, 520), ARMS):
        point(x, 123, arm)
        text(x + 16, 123, f"{arm}   {ARMS[arm][2]}", 11, bold=True)
    text(1358, 123, "Time in seconds   ·   Shorter is faster", 11, MUTED, align="right")

    for row, scope in enumerate(("ALL", "FOCUSED")):
        top = 155 + 262 * row
        for col, clock in enumerate(("API", "owned")):
            left = 42 + 677 * col
            right = left + 639
            times = [data[scope, r][clock] for r in (1, 2, 3)]
            passed = sum(t["pass"] is True for t in times)
            label = "API" if clock == "API" else "Fully owned"
            line(left, top, right, top, INK, 1)
            text(left, top + 25, f"{scope}   /   {label}", 14, bold=True)
            text(right, top + 25, f"{passed} of 3 pass", 11,
                 ARMS["C"][1] if passed == 3 else MUTED, True, "right")
            text(left, top + 56, "REP", 9, MUTED, True)
            text(right - 96, top + 56, "A − C (s)", 9, MUTED, True, "right")
            text(right, top + 56, "A/C − 1", 9, MUTED, True, "right")

            def xpos(seconds):
                return left + 60 + 378 * seconds / ticks[-1]

            for tick in ticks:
                x = xpos(tick)
                line(x, top + 70, x, top + 209)
                text(x, top + 56, f"{tick:g}", 10, MUTED, align="center")
            for i, t in enumerate(times):
                y = top + 93 + i * 47
                text(left, y, f"R{i + 1}", 11, bold=True)
                line(left + 60, y, left + 438, y, "#EBEFF3")
                if t["A"] is not None and t["C"] is not None:
                    line(xpos(t["A"]), y, xpos(t["C"]), y, "#8FA3B5", 2)
                for arm in ARMS:
                    if t[arm] is not None:
                        point(xpos(t[arm]), y - (13 if arm == "S" else 0), arm)
                gap, rel = t["gap_s"], t["relative"]
                text(right - 96, y, "—" if gap is None else f"{gap:+.3f}",
                     11, INK, False, "right")
                text(right, y, "—" if rel is None else f"{rel:+.1%}",
                     11, INK, True, "right")
            line(left, top + 214, right, top + 214)
            text(left, top + 232, "88 coordinates" if scope == "ALL" else "8 coordinates",
                 10, MUTED)
            if any(t["gap_s"] is None or t["relative"] is None for t in times):
                note = "Incomplete timing pairs"
            else:
                median_gap = sorted(t["gap_s"] for t in times)[1]
                median_rel = sorted(t["relative"] for t in times)[1]
                note = f"Paired medians     {median_gap:+.3f} s      {median_rel:+.1%}"
            text(right, top + 232, note, 10, MUTED, True, "right")

    line(42, 683, 1358, 683, INK, 1)
    text(42, 708, "Confirmation requires all three repetitions to pass separately for each scope and clock.",
         12, bold=True)
    text(42, 737, "Each requires a validated triplet within both limits. A must admit both routes, price streaming lower and finish by streaming.",
         10.5, MUTED)
    text(42, 764, "S and C must finish directly. C must beat S, and A must exceed C by both >50 ms and >25%. Dashes indicate missing comparisons.",
         10.5, MUTED)
    fig.savefig(output, format="png", dpi=160, metadata={"Software": "PGM FM42"})


if __name__ == "__main__":
    with mpl.rc_context(mpl.rcParamsDefault):
        render(json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2]))
