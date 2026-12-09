"""Build three vector PDF pages and matching PNGs from the FM41 Observatory export.

python -B research/difficulty41/figures.py output.pdf [tables-directory] [png-directory]
No engine, generated fixtures, planner, independent reference or live clocks are used.
"""
import json
import math
import sys
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle

DOC = Path(__file__).resolve().parents[2] / "documentation/difficulty41"
OUT = Path(sys.argv[1])
TABLES = Path(sys.argv[2]) if len(sys.argv) > 2 else DOC / "analysis"
IMG = Path(sys.argv[3]) if len(sys.argv) > 3 else DOC / "figures"
IMG.mkdir(parents=True, exist_ok=True)
OUT.parent.mkdir(parents=True, exist_ok=True)
OBS = json.loads((TABLES / "OBSERVATIONS.json").read_text())
FRESH = [r for r in OBS if r["arm"] == "primary"]
SERIES = ("low", "high", "odd")
NAMES = ("25% cross edges", "75% cross edges", "75% + one triangle edge")
SIZES = (36, 40, 44, 48)
SCOPES = ("ALL", "FOCUSED")
BY = {(r["series"], r["scope"], r["n"]): r for r in FRESH}
assert len(BY) == len(FRESH) == 24
assert sum(r["requested"] for r in FRESH) == 1104
W, H = 1008, 720
INK, MUTED, LINE = "#172D43", "#455F74", "#CCDAE3"
TEAL, RUST, PURPLE = "#00685F", "#A84415", "#5947A2"
BLUE, RED, GOLD = "#2266A4", "#A12D43", "#855800"
SOFT, PALE = "#F1F5F8", "#F9FBFC"
mpl.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "text.color": INK,
    "axes.labelcolor": MUTED, "axes.spines.top": False, "axes.spines.right": False,
    "axes.spines.left": False, "axes.spines.bottom": False, "xtick.color": MUTED,
    "ytick.color": MUTED, "xtick.major.size": 0, "ytick.major.size": 0,
    "pdf.fonttype": 42, "pdf.compression": 6, "path.simplify": False,
})


def label(f, x, y, s, size=10, color=INK, bold=False, align="left", **kwargs):
    return f.text(x/W, 1-y/H, s, ha=align, va="center", color=color,
                  fontsize=size, weight="bold" if bold else "normal", **kwargs)


def box(f, x, y, w, h, color, z=-3):
    f.add_artist(Rectangle((x/W, 1-(y+h)/H), w/W, h/H, lw=0, fc=color,
                           transform=f.transFigure, zorder=z))


def rule(f, x, y, xx, yy, color=LINE, lw=.8, z=0, **kw):
    f.add_artist(Line2D([x/W, xx/W], [1-y/H, 1-yy/H], lw=lw, color=color,
                        transform=f.transFigure, zorder=z, **kw))


def sheet(index, section, title, subtitle):
    f = plt.figure(figsize=(W/72, H/72), facecolor="white")
    label(f, 48, 34, "PGM     /     FM41       •       DIFFICULTY LADDER", 10.3, TEAL, True)
    label(f, 960, 34, f"{section.upper()}      /      0{index} OF 03", 10.3, MUTED, True, "right")
    label(f, 47, 73, title, 23, INK, True)
    label(f, 48, 105, subtitle, 11.8, MUTED)
    return f


def finish(f, pdf, stem, notes):
    rule(f, 48, 638, 960, 638)
    for i, t in enumerate(notes):
        label(f, 48, 658 + i*18, t, 10.15, MUTED)
    f.savefig(IMG / (stem + ".png"), dpi=160, metadata={"Software": "PGM FM41"})
    pdf.savefig(f)
    plt.close(f)


def method(r):
    if r.get("attempts", 0) > 1:
        return "Multiple"
    return {"native_exact": "Contraction", "stream": "Streaming",
            "block": "Block", "quotient": "Quotient"}.get(r.get("route"), "Other")


def result(r):
    if r["status"] == "NOT_RUN":
        return "Not run", MUTED, SOFT
    if r["validated_complete"]:
        name = method(r)
        return (name, RUST, "#FCEADF") if name == "Streaming" else (name, TEAL, "#DDF2EC")
    if r["complete"]:
        return "Unvalidated" if r["api_in_time"] else "Late", GOLD, "#FFF1CD"
    if r["published"]:
        return "Partial", RED, "#F9E5E8"
    if r["status"] != "COMPLETED":
        return {"EXTERNAL_TIMEOUT": "Owner timeout", "MEMORY_EXIT": "Memory stop"}.get(
            r["status"], "No return"), RED, "#F9E5E8"
    return {"DEADLINE": "Deadline", "MEMORY": "Memory", "REFUSED": "Refused",
            "BITS": "Bit limit"}.get(r["api_outcome"], "Incomplete"), RED, "#F9E5E8"


def coverage(pdf):
    count = sum(r["validated_complete"] for r in FRESH)
    valid = sum(r["validated_coordinates"] for r in FRESH)
    complete = sum(r["engine_complete"] for r in FRESH)
    f = sheet(1, "Fresh coverage", f"{count} of 24 requests validated through 48 variables",
              f"The engine completed {complete} ordinary calls in time. Exact checks covered {valid:,} of 1,104 requested coordinates.")
    label(f, 48, 151, "Graph", 11, MUTED, True)
    label(f, 222, 151, "Scope", 11, MUTED, True)
    for ix, n in enumerate(SIZES):
        label(f, 380+166*ix, 151, f"{n} variables", 12, INK, True, "center")
    rule(f, 48, 169, 960, 169)
    for si, s in enumerate(SERIES):
        top = 181 + 138*si
        part = [r for r in FRESH if r["series"] == s]
        nval = sum(r["validated_complete"] for r in part)
        label(f, 48, top+39, ("25% bipartite", "75% bipartite", "75% + odd edge")[si], 13.1, INK, True)
        label(f, 48, top+63, f"{nval} of 8 validated", 11, MUTED)
        label(f, 48, top+84, f"{sum(r['validated_coordinates'] for r in part):,} / 368 coordinates", 10, MUTED)
        for qi, q in enumerate(SCOPES):
            y = top+qi*63
            label(f, 222, y+30, ("All", "Focused")[qi], 11, INK, True)
            for ix, n in enumerate(SIZES):
                x = 380+166*ix
                r = BY[(s, q, n)]
                title, c, bg = result(r)
                box(f, x-80, y, 160, 58, bg)
                label(f, x, y+19.5, title, 12.1, c, True, "center")
                t = r.get("api_s")
                clock = f"{t:.2f} s" if t is not None else "no API time"
                detail = f"{r['validated_coordinates']} / {r['requested']}    ·    {clock}"
                label(f, x, y+40, detail, 10.3, c, False, "center")
    counts = {m: sum(r["validated_complete"] and method(r) == m for r in FRESH)
              for m in ("Contraction","Streaming")}
    for x, c, bg, name in [(48, TEAL, "#DDF2EC", f"Validated contraction   {counts['Contraction']}"),
                           (282, RUST, "#FCEADF", f"Validated streaming   {counts['Streaming']}"),
                           (507, RED, "#F9E5E8", f"Incomplete   {sum(not r['complete'] and r['status']!='NOT_RUN' for r in FRESH)}"),
                           (655, GOLD, "#FFF1CD", f"Unvalidated or late   {sum(r['complete'] and not r['validated_complete'] for r in FRESH)}"),
                           (854, MUTED, SOFT, f"Not run   {sum(r['status']=='NOT_RUN' for r in FRESH)}")]:
        box(f, x, 602, 16, 13, bg)
        box(f, x, 602, 3, 13, c)
        label(f, x+24, 608.5, name, 10.1, c, True)
    finish(f, pdf, "coverage", [
        "Each cell gives independently checked coordinates / requested coordinates and public API time. Only the first ordinary call counts.",
        "All covers both states of every variable. Focused covers both states of four variables. Both require global normalization.",
        "Each odd control adds one edge within the left side of the 75% graph. Every call retains the 20 s API, 22 s owned and 3 GiB limits.",
    ])


def work(pdf):
    ceiling = [r for r in FRESH if r["n"]==48 and r["series"] in ("low", "high")]
    assert all(r["planned_stream_units"] > r["full_window_unit_ceiling"] for r in ceiling)
    units = {q: BY["high", q, 48]["planned_stream_units"]/1e6 for q in SCOPES}
    f = sheet(2, "Admission", "The stream work forecast exceeded the limit at 48 variables",
              f"At both densities the planner forecast {units['ALL']:.0f}M units for All and {units['FOCUSED']:.0f}M for Focused. The full 20 s window allows at most 400M.")
    for si, s in enumerate(SERIES):
        x = 104+293*si
        label(f, x+118, 150, NAMES[si], 12.2, INK, True, "center")
    for row in range(2):
        series_keys = ([("planned_native_units", TEAL), ("planned_stream_units", RUST)] if row == 0 else
                       [("planned_native_bytes", TEAL), ("peak_including_owner_bytes", BLUE)])
        denom = 1e6 if row == 0 else 2**20
        limit = 400 if row == 0 else 3072
        all_y = [r[k]/denom for k, _ in series_keys for r in FRESH if r.get(k) and r[k] > 0]
        low = min([limit/10] + all_y)
        high = max([limit*1.2] + all_y)
        lo = math.floor(math.log10(low))
        hi = math.ceil(math.log10(high))
        def fmt(x):
            if x < 1:
                return f"{x:.{max(1, -round(math.log10(x)))}f}"
            if x < 10000:
                return f"{x:,.0f}"
            return f"{x/1000:g}k"
        ticks = [10**i for i in range(lo, hi+1)]
        y = 176+222*row
        for si, s in enumerate(SERIES):
            ax = f.add_axes([(104+293*si)/W, 1-(y+146)/H, 240/W, 146/H])
            ax.set_facecolor(PALE)
            ax.set_yscale("log")
            ax.minorticks_off()
            ax.set_xlim(34.7, 49.3)
            ax.set_ylim(10**lo / 1.15, 10**hi * 1.14)
            ax.set_xticks(SIZES)
            ax.set_yticks(ticks)
            ax.set_yticklabels([fmt(v) for v in ticks] if si == 0 else [])
            ax.tick_params(axis="both", labelsize=9.3, pad=5)
            if si == 0:
                ax.set_ylabel("Million units" if row == 0 else "MiB", fontsize=10, labelpad=7)
            ax.set_axisbelow(True)
            ax.grid(axis="y", color=LINE, linewidth=.6)
            ax.axhspan(limit, 10**hi*1.14, color="#FAECEA", zorder=0)
            ax.axhline(limit, color=RED, linewidth=1, ls=(0, (4, 2)), zorder=1)
            for ki, (key, color) in enumerate(series_keys):
                if key == "planned_stream_units" and s == "odd":
                    continue
                for qi, q in enumerate(SCOPES):
                    values = []
                    for n in SIZES:
                        r = BY[s, q, n]
                        v = r.get(key)
                        values.append(v/denom if v and v > 0 else math.nan)
                    # Small symmetric offsets reveal identical all/focused forecasts.
                    xx = [n + (-.19 if qi == 0 else .19) for n in SIZES]
                    ax.plot(xx, values, color=color, alpha=.78, lw=1.45,
                            ls="-" if qi == 0 else (0,(2,1.6)), zorder=3)
                    ax.scatter(xx, values, marker="o" if qi == 0 else "s", s=27,
                               facecolor=color if qi == 0 else "white",
                               linewidths=1.25, edgecolor=color, zorder=4)
            if row == 0:
                label(f, 104+293*si-9, 358, "Width", 9.5, MUTED, False, "right")
                for n in SIZES:
                    widths = [BY[s,q,n].get("planned_width") for q in SCOPES]
                    width = " / ".join(str(v) if v is not None else "–" for v in dict.fromkeys(widths))
                    label(f, 104+293*si + (n-34.7)/(49.3-34.7)*240, 358, width, 10, INK, True, "center")
    for x, c, name in [(48, TEAL, "Contraction forecast"), (236, RUST, "Stream forecast"),
                       (402, BLUE, "Sampled peak RSS"), (580, RED, "400M units or 3 GiB")]:
        rule(f, x, 592, x+17, 592, c, 2, ls=(0,(3,2)) if c==RED else "-")
        label(f, x+23, 592, name, 10.2, c, True)
    label(f, 793, 592, "●   All      □   Focused", 10.2, INK, True)
    label(f, 48, 618, "Horizontal axis • total variables. Width is the induced width of the proposed order, shown as All / Focused when different.", 10.25, MUTED)
    finish(f, pdf, "admission", [
        "Both vertical axes use logarithmic scales. The shaded area exceeds even the full API work allowance or the 3 GiB memory cap.",
        "Actual dispatch also reserves time for setup and return. Odd controls cannot stream. Missing estimates have no point.",
        "Peak RSS includes the owner and all sampled descendants of the ordinary call, even when another method ran. Forecasts describe candidates.",
    ])


def arm_label(row):
    if row["direct_success"]:
        return "ok", TEAL
    if row["api_outcome"] == "UNAVAILABLE":
        return "n/a", MUTED
    if row["status"] == "NOT_RUN":
        return "–", MUTED
    if row["complete"] and not row["validated_complete"]:
        return "?", GOLD
    if row["validated_complete"]:
        return "fb", PURPLE
    return "×", RED


def pricing(pdf):
    p = json.loads((TABLES / "PAIRS.json").read_text())
    lookup = {r["id"]: r for r in OBS}
    p.sort(key=lambda r: (r["n"], r["p_quarters"], r["scope"], r["repetition"]))
    gaps = [r["regret_" + c + "_s"]*1000 for r in p for c in ("api", "owned")
            if r.get("regret_" + c + "_s") is not None]
    bound = max([100] + [abs(x) for x in gaps])
    cross = [v for v in (50, 100, 250, 500, 1000, 2000, 5000, 10000, 20000) if v >= bound]
    span = cross[0] if cross else math.ceil(bound / 1000)*1000
    def offset(v):
        return 79*math.asinh(v/50) / math.asinh(span/50)
    def ms(v):
        return f"{v:+,.0f}" if abs(v) >= 100 else f"{v:+.1f}"
    def rel(v):
        return f"{v:+.0%}" if abs(v) >= .995 else f"{v:+.1%}"
    flags = [sum(bool(r.get("flag_"+k)) for r in p) for k in ("api", "owned")]
    rescues = sum(r["completion_rescue"] for r in p)
    assert all(r["series"]=="high" and r["repetition"]==1 and r["stage"]=="primary"
               for r in p if r.get("flag_api") or r.get("flag_owned"))
    assert all(r.get("flag_api")==r.get("flag_owned") for r in p)
    assert all(r["stream_outcome"]=="UNAVAILABLE" and r["route"]=="native_exact"
               and r["contraction_successful"] for r in p if r["n"]==48)
    f = sheet(3, "Choice quality", f"{flags[0]} dense requests crossed both timing thresholds",
              "A positive difference means the ordinary call took longer than the fastest validated companion on that clock.")
    cols = [64, 112, 165, 218, 267, 313, 345]
    for x, s in zip(cols, ["Vars", "Cross", "Scope", "Run", "Auto", "S", "C"]):
        label(f, x, 152, s, 10.0, MUTED, True, "center")
    y0, last = 177, 553
    step = (last-y0) / max(1,len(p)-1)
    centers = [461, 765]
    for cx, title in zip(centers, ["Public API", "Owned time"]):
        label(f, cx, 137, title, 10.8, INK, True, "center")
        for v in ([-span,-100,0,100,span] if span>=2000 else [-span,0,span]):
            label(f, cx+offset(v), 153, f"{v:+,}" if v else "0", 8.5, MUTED, False, "center")
            rule(f, cx+offset(v), 165, cx+offset(v), last+step*.5,
                 INK if v == 0 else LINE, .8 if v == 0 else .5, z=-1)
        label(f, cx+140, 151, "Δ ms", 9.5, MUTED, True, "right")
        label(f, cx+193, 151, "Δ %", 9.5, MUTED, True, "right")
    rule(f, 48, 165, 960, 165)
    for i, r in enumerate(p):
        y = y0 + i*step
        if i % 2 == 0:
            box(f, 48, y-.48*step, 912, step*.96, SOFT)
        if i and p[i-1]["n"] != r["n"]:
            rule(f, 48, y-.5*step, 960, y-.5*step)
        au = lookup[r["auto_id"]]
        auto = {"Contraction": "C", "Streaming": "S", "Multiple": "Mix"}.get(method(au), "Other")
        if not r["auto_valid"]:
            auto = arm_label(au)[0]
        parts = [str(r["n"]), f"{r['p_quarters']*25}%", "All" if r["scope"] == "ALL" else "Focus",
                 str(r["repetition"]), auto]
        for k, (x, s) in enumerate(zip(cols, parts)):
            color = INK if k < 4 else (TEAL if s == "C" else RUST if s == "S" else RED)
            label(f, x, y, s, 9.4, color, k == 4 or k == 3 and r["repetition"] > 1, "center")
        for x, key in zip(cols[5:], ["stream_id", "contraction_id"]):
            s, c = arm_label(lookup[r[key]])
            label(f, x, y, s, 9.1, c, s in ("×", "?"), "center")
        for cx, k in zip(centers, ("api", "owned")):
            v = r.get("regret_"+k+"_s")
            if v is None:
                note = ("Rescue" if r["completion_rescue"] else "No valid companion"
                        if r["auto_valid"] else "No valid ordinary result")
                label(f, cx+53, y, note, 9.1, RED if r["completion_rescue"] else MUTED, False, "center")
                continue
            alert = r["flag_"+k]
            v *= 1000
            c = RED if alert else RUST if v > 0 else TEAL
            dx = offset(v)
            rule(f, cx, y, cx+dx, y, c, 1.55, 2)
            rule(f, cx+dx, y, cx+dx, y, c, 0, 3,
                 marker="D" if alert else "o", markersize=4.4 if alert else 3.9)
            label(f, cx+140, y, ms(v), 9.4, c, alert, "right")
            label(f, cx+193, y, rel(r["increase_"+k]), 9.4, c, alert, "right")
    label(f, 48, 583, f"◆  Both thresholds exceeded      {flags[0]} API     /     {flags[1]} owned", 10.2, RED, True)
    label(f, 957, 583, f"{rescues} completion rescues   •   {len(p)} triplets", 10.2, INK, True, "right")
    label(f, 48, 605, "S = streaming. C = contraction. Both 32-variable rows are FM40 anchors. Each ok marks a validated completion by the intended route.", 9.95, MUTED)
    label(f, 48, 622, "At 48 variables streaming was unavailable (n/a). Every gap there compares two runs of contraction. No 48-variable stream time was measured.", 9.95, MUTED)
    finish(f, pdf, "pricing", [
        "Signed time gaps use the same asinh scale in both panels, linear near zero. Relative gaps divide by the fastest eligible companion.",
        "A diamond marks a loss above 25% and 50 ms. Neither selected request crossed both thresholds on all three runs on either clock.",
        "Owned time includes binding, startup, the API, output, verification, cleanup and durable records. Repetitions never increase coverage.",
    ])


if __name__ == "__main__":
    with PdfPages(OUT, metadata={"Title": "PGM FM41 | Difficulty ladder",
                                 "Author": "PGM research", "CreationDate": None,
                                 "ModDate": None}) as book:
        coverage(book)
        work(book)
        pricing(book)
