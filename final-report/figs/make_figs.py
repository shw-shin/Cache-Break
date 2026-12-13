"""Figures for the final report (IEEE 2-column).

Run from the project root:
    uv run --with numpy --with matplotlib python final-report/figs/make_figs.py

Body:     R1 (1 column), R2 (2 columns), R3_mountains_seq_shuffled (2 columns, Fig. 6)
          (R3 = sequential row alone, kept for reference)
Appendix (report numbering): A1 sequential latency vs stride, A2 M3 vs M1 sequential,
          A3 run-to-run spread, A4 Sattolo/FY ratio
          (the shuffled mountains are now row (b) of body Fig. 6)
All values: median of the 3 runs (A4 also shows min-max).
"""
import glob
import os
import statistics as st

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FixedLocator, NullLocator

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.dirname(os.path.abspath(__file__))

# name, results folder, line stride in elements (8 B each), spec sizes (bytes), colour, marker
K, M = 1024, 1024 * 1024
PLAT = {
    "i7":    ("Intel i7-13700H",  "results-i7",    8,  {"L1": 48 * K,  "L2": 1280 * K, "L3": 24 * M}, "#257de0", "o"),
    "clear": ("Xeon E5-2640 v4",  "results-clear", 8,  {"L1": 32 * K,  "L2": 256 * K,  "L3": 25 * M}, "#f47230", "s"),
    "rpi5":  ("Raspberry Pi 5",   "results-rpi",   8,  {"L1": 64 * K,  "L2": 512 * K,  "L3": 2 * M},  "#00b894", "^"),
    "m3":    ("Apple M3",         "results-m3",    16, {"L1": 128 * K, "L2": 16 * M},                 "#f2a600", "D"),
    "m1":    ("Apple M1",         "results-m1",    16, {"L1": 128 * K, "L2": 12 * M},                 "#ee7fac", "v"),
}
THR = 1.3
INK, INK2, GRID = "#191919", "#666666", "#e7e7e7"

plt.rcParams.update({
    "font.size": 8, "axes.titlesize": 8, "axes.labelsize": 8, "legend.fontsize": 7,
    "xtick.labelsize": 7, "ytick.labelsize": 7, "axes.edgecolor": "#c2c2c2",
    "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.titlecolor": INK, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.5,
    "axes.spines.top": False, "axes.spines.right": False, "lines.linewidth": 1.2,
    "savefig.dpi": 300, "savefig.bbox": "tight",
})


# ------------------------------------------------------------------ data
def load(folder, mode):
    """{(size, stride): [ns run1, run2, run3]}"""
    f = [x for x in glob.glob(os.path.join(ROOT, "results-data", folder, "*.csv"))
         if f"_m{mode}_" in os.path.basename(x)][0]
    d = {}
    for line in open(f):
        if line.startswith("#") or line.startswith("size"):
            continue
        r = line.strip().split(",")
        if len(r) < 10:
            continue
        d.setdefault((int(r[0]), int(r[3])), []).append(float(r[7]))
    return d


DATA = {p: {m: load(v[1], m) for m in (0, 1, 2)} for p, v in PLAT.items()}
SIZES = sorted({k[0] for k in DATA["i7"][2]})
STRIDES = sorted({k[1] for k in DATA["i7"][2]})


def curve(p, mode, stride, fn=st.median):
    d = DATA[p][mode]
    return np.array([fn(d[(s, stride)]) for s in SIZES])


def steps(y):
    """1.3 rule: y[i]/y[i-1] >= THR; consecutive flags = one transition.
    Returns (last fast size, last size of the cluster)."""
    flags = [i for i in range(1, len(y)) if y[i] / y[i - 1] >= THR]
    out, cl = [], []
    for i in flags:
        if cl and i != cl[-1] + 1:
            out.append((SIZES[cl[0] - 1], SIZES[cl[-1]]))
            cl = []
        cl.append(i)
    if cl:
        out.append((SIZES[cl[0] - 1], SIZES[cl[-1]]))
    return out


def size_axis(ax):
    ax.set_xscale("log", base=2)
    ticks = [4 * K, 32 * K, 256 * K, 2 * M, 16 * M, 128 * M]
    ax.xaxis.set_major_locator(FixedLocator(ticks))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xticklabels(["4K", "32K", "256K", "2M", "16M", "128M"])
    ax.set_xlim(4 * K, 320 * M)


def ns_axis(ax, lo=0.2, hi=200):
    ax.set_yscale("log")
    ax.set_ylim(lo, hi)
    ax.yaxis.set_major_locator(FixedLocator([0.3, 1, 3, 10, 30, 100]))
    ax.yaxis.set_minor_locator(NullLocator())
    ax.set_yticklabels(["0.3", "1", "3", "10", "30", "100"])


def save(fig, name):
    fig.savefig(os.path.join(OUT, name + ".png"))
    fig.savefig(os.path.join(OUT, name + ".pdf"))
    plt.close(fig)
    print("wrote", name)


def fmt(b):
    return f"{b // M} MB" if b >= M else f"{b // K} KB"


# ------------------------------------------------------------------ R1
def r1():
    fig, ax = plt.subplots(figsize=(3.5, 2.5))
    for p, (name, _, ls, _, c, mk) in PLAT.items():
        ax.plot(SIZES, curve(p, 2, ls), color=c, marker=mk, ms=2.5, mew=0,
                label=f"{name} ({ls * 8} B)")
    size_axis(ax)
    ns_axis(ax, 0.5, 200)
    ax.set_xlabel("array size (bytes)")
    ax.set_ylabel("latency (ns per access)")
    ax.legend(frameon=False, loc="upper left")
    save(fig, "R1_shuffled_overview")


# ------------------------------------------------------------------ R2
def r2():
    fig, axes = plt.subplots(1, 5, figsize=(7.16, 2.3), sharey=True)
    for ax, (p, (name, _, ls, spec, c, mk)) in zip(axes, PLAT.items()):
        shuf, seq = curve(p, 2, ls), curve(p, 0, ls)
        for a, b in steps(shuf):
            ax.axvspan(a, b, color="#ec4647", alpha=0.15, lw=0)
        for lvl, s in spec.items():
            ax.axvline(s, color=INK2, ls=":", lw=0.8)
            ax.text(s, 150, lvl, fontsize=6, color=INK2, ha="center", va="bottom")
        ax.plot(SIZES, shuf, color=c, label="shuffled (Fisher-Yates)")
        ax.plot(SIZES, seq, color=c, ls="--", label="sequential")
        # L1 estimate: last size before the first transition
        l1 = steps(shuf)[0][0]
        y = shuf[SIZES.index(l1)]
        ax.plot([l1], [y], "o", ms=4, mfc="white", mec=INK, mew=0.8)
        ax.annotate(f"L1 = {fmt(l1)}", (l1, y), xytext=(3, -11), textcoords="offset points",
                    fontsize=6.5, color=INK, ha="left")
        size_axis(ax)
        ax.set_xticks([4 * K, 256 * K, 16 * M])
        ax.set_xticklabels(["4K", "256K", "16M"])
        ns_axis(ax, 0.2, 200)
        ax.set_title(f"{name}\nstride {ls * 8} B")
        ax.set_xlabel("array size")
    axes[0].set_ylabel("latency (ns per access)")
    h = [plt.Line2D([], [], color=INK2, label="shuffled (Fisher-Yates)"),
         plt.Line2D([], [], color=INK2, ls="--", label="sequential"),
         plt.Line2D([], [], color=INK2, ls=":", lw=0.8, label="vendor spec"),
         plt.Rectangle((0, 0), 1, 1, color="#ec4647", alpha=0.15, label=f"transition (ratio ≥ {THR})")]
    fig.legend(handles=h, loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, -0.07))
    fig.tight_layout(w_pad=0.6)
    save(fig, "R2_capacity_seq_vs_shuffled")


# ------------------------------------------------------------------ mountains
def mountain(mode, name, logz, zmax, thru=False, azim=-60, elev=25, rows=None):
    """rows: list of (mode, row label) for a multi-row figure; default one row of `mode`."""
    rows = rows or [(mode, None)]
    st16 = [s for s in STRIDES if s <= 16]
    fig = plt.figure(figsize=(7.16, 1.9 * len(rows)))
    X, Y = np.meshgrid(np.log2(SIZES), st16)
    firsts = [_mountain_row(fig, r, len(rows), mode, st16, X, Y, logz, zmax, thru, azim, elev,
                            titles=(r == 0))
              for r, (mode, _) in enumerate(rows)]
    fig.subplots_adjust(left=0, right=0.96, wspace=0.12, hspace=0.05)
    for r, (ax, (_, rlab)) in enumerate(zip(firsts, rows)):
        if rlab:
            pos = ax.get_position()
            # row 0 carries the machine titles, so its label goes above them
            fig.text(0.005, pos.y1 + (0.075 if r == 0 else 0.01), rlab, fontsize=8, color=INK,
                     fontweight="bold", ha="left", va="bottom")
    save(fig, name)


def _mountain_row(fig, r, nrows, mode, st16, X, Y, logz, zmax, thru, azim, elev, titles=True):
    """Draw one row of 5 mountains; returns the row's first axes."""
    first = None
    for k, (p, (title, *_)) in enumerate(PLAT.items()):
        Z = np.array([curve(p, mode, s) for s in st16])
        ax = fig.add_subplot(nrows, 5, r * 5 + k + 1, projection="3d")
        if thru:
            Z = 8.0 / Z * 1000.0          # MB/s: one 8-byte load per access
        Zp = np.log10(Z) if logz else Z
        ax.plot_surface(X, Y, Zp, cmap="viridis", vmin=np.log10(0.3) if logz else 0,
                        vmax=np.log10(zmax) if logz else zmax, lw=0, antialiased=True)
        first = first or ax
        if titles:
            ax.set_title(title, pad=0)
        ax.set_xticks([13, 18, 23, 28])
        ax.set_xticklabels(["8K", "256K", "8M", "256M"], fontsize=5)
        ax.set_yticks([1, 8, 16])
        ax.set_yticklabels(["8", "64", "128"], fontsize=5)
        if logz:
            ax.set_zlim(np.log10(0.3), np.log10(zmax))
            ax.set_zticks([0, 1, 2])
            ax.set_zticklabels(["1", "10", "100"], fontsize=5)
        else:
            ax.set_zlim(0, zmax)
            ax.set_zticks([0, 10000, 20000])
            ax.set_zticklabels(["0", "10k", "20k"], fontsize=5)
        ax.set_xlabel("size", fontsize=6, labelpad=-8)
        ax.set_ylabel("stride (B)", fontsize=6, labelpad=-8)
        if k == 0:
            ax.set_zlabel("MB/s" if thru else "latency (ns)", fontsize=6, labelpad=-8)
        ax.tick_params(pad=-3)
        ax.view_init(elev=elev, azim=azim)
    return first


# ------------------------------------------------------------------ A2 stride slices
def a2():
    fig, axes = plt.subplots(1, 5, figsize=(7.16, 2.0), sharey=False)
    sx = [s * 8 for s in STRIDES]
    for ax, (p, (name, _, ls, spec, c, mk)) in zip(axes, PLAT.items()):
        for size, lab, lst in [(16 * K, "16 KB", ":"), (4 * spec["L1"], f"{fmt(4 * spec['L1'])}", "--"),
                               (256 * M, "256 MB", "-")]:
            y = [st.median(DATA[p][0][(size, s)]) for s in STRIDES]
            ax.plot(sx, y, color=c, ls=lst, marker=mk, ms=2, mew=0, label=lab)
        ax.axvline(ls * 8, color=INK2, lw=0.8, ls=":")
        ax.set_xscale("log", base=2)
        ax.set_xticks([8, 32, 128])
        ax.set_xticklabels(["8", "32", "128"])
        ax.xaxis.set_minor_locator(NullLocator())
        ax.set_title(name)
        ax.set_xlabel("stride (B)")
        ax.legend(frameon=False, fontsize=5.5, loc="upper left")
    axes[0].set_ylabel("sequential latency (ns)")
    fig.tight_layout(w_pad=0.5)
    save(fig, "A1_stride_sequential")


# ------------------------------------------------------------------ A3 Sattolo / FY
def a3():
    fig, ax = plt.subplots(figsize=(3.5, 2.2))
    for p, (name, _, ls, _, c, mk) in PLAT.items():
        ax.plot(SIZES, curve(p, 1, ls) / curve(p, 2, ls), color=c, marker=mk, ms=2, mew=0, label=name)
    ax.axhline(1, color=INK2, lw=0.8)
    size_axis(ax)
    ax.set_ylim(0.6, 1.7)
    ax.set_xlabel("array size (bytes)")
    ax.set_ylabel("Sattolo / Fisher-Yates latency")
    ax.legend(frameon=False, ncol=2, fontsize=6)
    save(fig, "A4_sattolo_vs_fy")


# ------------------------------------------------------------------ A4 spread
def a4():
    fig, axes = plt.subplots(1, 5, figsize=(7.16, 2.0), sharey=True)
    for ax, (p, (name, _, ls, _, c, mk)) in zip(axes, PLAT.items()):
        lo, hi = curve(p, 2, ls, min), curve(p, 2, ls, max)
        ax.fill_between(SIZES, lo, hi, color=c, alpha=0.3, lw=0, label="min-max of 3 runs")
        ax.plot(SIZES, curve(p, 2, ls), color=c, label="median")
        size_axis(ax)
        ax.set_xticks([4 * K, 256 * K, 16 * M])
        ax.set_xticklabels(["4K", "256K", "16M"])
        ns_axis(ax, 0.5, 200)
        ax.set_title(name)
        ax.set_xlabel("array size")
    axes[0].set_ylabel("shuffled latency (ns)")
    axes[0].legend(frameon=False, fontsize=6, loc="upper left")
    fig.tight_layout(w_pad=0.5)
    save(fig, "A3_run_spread")


# ------------------------------------------------------------------ A5 M3 vs M1 sequential
def a5():
    fig, axes = plt.subplots(1, 2, figsize=(7.16, 2.2), sharey=True)
    for ax, p in zip(axes, ["m3", "m1"]):
        name, _, ls, _, c, _ = PLAT[p]
        l1 = curve(p, 2, ls)[0]
        for s, lst in [(1, "-"), (2, "--"), (4, ":")]:
            ax.plot(SIZES, curve(p, 0, s), color=c, ls=lst, label=f"sequential, stride {s * 8} B")
        ax.axhline(l1, color=INK2, lw=0.8, ls="-.")
        ax.text(5 * K, l1 * 1.25, f"shuffled L1 latency {l1:.2f} ns", fontsize=6, color=INK2)
        size_axis(ax)
        ns_axis(ax, 0.2, 3)
        ax.set_title(name)
        ax.set_xlabel("array size (bytes)")
        ax.legend(frameon=False, fontsize=6, loc="upper right")
    axes[0].set_ylabel("latency (ns per access)")
    fig.tight_layout()
    save(fig, "A2_m3_vs_m1_sequential")


if __name__ == "__main__":
    r1()
    r2()
    mountain(0, "R3_sequential_mountains", logz=True, zmax=150, azim=-120, elev=22)
    # body Fig. 6: (a) sequential over (b) shuffled, same z scale
    mountain(0, "R3_mountains_seq_shuffled", logz=True, zmax=150, azim=-120, elev=22,
             rows=[(0, "(a) Sequential"), (2, "(b) Shuffled (Fisher-Yates)")])
    # appendix, numbered as in the report (Fig. A1-A4)
    a2()   # -> A1_stride_sequential
    a5()   # -> A2_m3_vs_m1_sequential
    a4()   # -> A3_run_spread
    a3()   # -> A4_sattolo_vs_fy
