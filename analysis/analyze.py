"""Cache Break - full analysis (ELEC554).

Run:  uv run --with numpy --with matplotlib python analysis/analyze.py [--thr 1.3]

Outputs (analysis/figs/, analysis/out/):
  F1 mountain_<p>.png      memory mountain (latency) - sequential (mode 0) and shuffled (mode 2)
  F2 capacity_all.png      shuffled latency vs size at line stride, all platforms
  F3 capacity_grid.png     same, one panel per platform, MIN-MAX band + spec + detected boundaries
  F4 prefetch.png          sequential vs shuffled at line stride (prefetcher effect)
  F5 stride_slices.png     latency vs stride at an L1 / L2-region / DRAM size
  F6 sattolo_vs_fy.png     mode1 / mode2 ratio
  F7 spread.png            run-to-run spread (MAX-MIN)/MEDIAN
  F8 apple_seq.png         M1 vs M3 sequential small strides (M3 below L1 latency)
  out/summary.txt, out/boundaries.csv, out/levels.csv
"""
from __future__ import annotations

import argparse
import os
import sys

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FixedLocator, FuncFormatter  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cb_data import ORDER, PLATFORMS, MODES, load_all, fmt_size  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "figs")
OUT = os.path.join(HERE, "out")
os.makedirs(FIG, exist_ok=True)
os.makedirs(OUT, exist_ok=True)

COL = {"i7": "#2a6fdb", "clear": "#7b3fbf", "rpi5": "#c2410c", "m3": "#0f8a5f", "m1": "#9a8a00"}
plt.rcParams.update({"figure.dpi": 110, "savefig.dpi": 150, "font.size": 9,
                     "axes.grid": True, "grid.alpha": 0.3})

size_fmt = FuncFormatter(lambda v, _: fmt_size(int(round(v))))


def log2_ticks(ax, sizes, axis="x"):
    ticks = [s for s in sizes if (s & (s - 1)) == 0 and int(np.log2(s)) % 2 == 0]
    if axis == "x":
        ax.set_xscale("log", base=2)
        ax.xaxis.set_major_locator(FixedLocator(ticks))
        ax.xaxis.set_major_formatter(size_fmt)
        ax.xaxis.set_minor_locator(FixedLocator([]))


def line_stride(p):
    return PLATFORMS[p]["line"] // 8


# ---------------------------------------------------------------- boundaries
def detect(sizes, y, thr):
    """Step rule: y[i]/y[i-1] >= thr. Consecutive flags = one cluster; keep the first.
    Returns list of (last_fast_size, first_slow_size, ratio_of_cluster)."""
    flags = [i for i in range(1, len(y)) if y[i] / y[i - 1] >= thr]
    out, prev = [], -10
    for i in flags:
        if i == prev + 1 and out:
            a, b, r = out[-1]
            out[-1] = (a, sizes[i], y[i] / y[sizes.tolist().index(a)])
        else:
            out.append((sizes[i - 1], sizes[i], y[i] / y[i - 1]))
        prev = i
    return out


def level_latency(sizes, y, lo, hi):
    """Median latency over sizes in [lo, hi]."""
    m = (sizes >= lo) & (sizes <= hi)
    return float(np.median(y[m])) if m.any() else float("nan")


# ---------------------------------------------------------------- F1 mountains
def mountain(D, p):
    t0, t2 = D[(p, 0)], D[(p, 2)]
    jmax = int(np.where(t0.strides == 16)[0][0]) + 1          # strides 1..16 (CSAPP style)
    st = t0.strides[:jmax]
    X, Y = np.meshgrid(st, np.log2(t0.sizes))
    fig = plt.figure(figsize=(13, 5.2))
    for k, (t, title, logz) in enumerate([(t0, "sequential (mode 0)", False),
                                          (t2, "shuffled, Fisher-Yates (mode 2)", True)]):
        ax = fig.add_subplot(1, 2, k + 1, projection="3d")
        Z = t.med[:, :jmax]
        Zp = np.log10(Z) if logz else Z
        ax.plot_surface(X, Y, Zp, cmap="viridis_r", linewidth=0.15, edgecolor="k",
                        antialiased=True, alpha=0.95)
        ax.set_xlabel("stride (x8 bytes)")
        ax.set_ylabel("size")
        yt = [v for v in range(13, 29, 2)]
        ax.set_yticks(yt)
        ax.set_yticklabels([fmt_size(2 ** v) for v in yt])
        if logz:
            zv = [1, 3, 10, 30, 100]
            ax.set_zticks(np.log10(zv))
            ax.set_zticklabels([str(v) for v in zv])
            ax.set_zlabel("ns / access (log)")
        else:
            ax.set_zlabel("ns / access")
        ax.set_xticks([1, 4, 8, 12, 16])
        ax.view_init(elev=25, azim=-135)
        ax.set_title(title)
    fig.suptitle(f"Memory mountain (latency, median of 3) - {PLATFORMS[p]['name']}", fontsize=12)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, f"F1_mountain_{p}.png"))
    plt.close(fig)


def mountain_grid(D):
    """All 5 sequential mountains side by side with a common z range."""
    fig = plt.figure(figsize=(20, 4.6))
    zmax = max(D[(p, 0)].med[:, :16].max() for p in ORDER)
    for k, p in enumerate(ORDER):
        t0 = D[(p, 0)]
        st = t0.strides[:16]
        X, Y = np.meshgrid(st, np.log2(t0.sizes))
        ax = fig.add_subplot(1, 5, k + 1, projection="3d")
        ax.plot_surface(X, Y, t0.med[:, :16], cmap="viridis_r", linewidth=0.1, edgecolor="k",
                        vmin=0, vmax=zmax)
        ax.set_zlim(0, zmax)
        yt = list(range(13, 29, 3))
        ax.set_yticks(yt)
        ax.set_yticklabels([fmt_size(2 ** v) for v in yt], fontsize=7)
        ax.set_xticks([1, 8, 16])
        ax.set_xlabel("stride")
        ax.set_zlabel("ns")
        ax.view_init(elev=25, azim=-135)
        ax.set_title(PLATFORMS[p]["name"], fontsize=9)
    fig.suptitle("Sequential memory mountains (mode 0), same z scale", fontsize=12)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "F1_mountain_all_seq.png"))
    plt.close(fig)


# ---------------------------------------------------------------- F2/F3 capacity
def capacity(D, thr, rows_b, rows_l):
    fig, axs = plt.subplots(1, 2, figsize=(13, 4.8))
    for p in ORDER:
        t = D[(p, 2)]
        j = t.col(line_stride(p))
        for ax in axs:
            ax.plot(t.sizes, t.med[:, j], "-o", ms=2.5, color=COL[p],
                    label=f"{PLATFORMS[p]['name']} (stride {PLATFORMS[p]['line']} B)")
    for ax in axs:
        log2_ticks(ax, D[("i7", 2)].sizes)
        ax.set_xlabel("array size")
        ax.set_ylabel("ns / access (median of 3)")
    axs[0].set_yscale("log")
    axs[0].set_title("Shuffled (Fisher-Yates), one node per cache line - log y")
    axs[1].set_ylim(0, 25)
    axs[1].set_title("same, zoom 0-25 ns (L1 / L2 / L3 region)")
    axs[0].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "F2_capacity_all.png"))
    plt.close(fig)

    fig, axs = plt.subplots(2, 3, figsize=(15, 8))
    axs = axs.ravel()
    for k, p in enumerate(ORDER):
        ax = axs[k]
        t1, t2 = D[(p, 1)], D[(p, 2)]
        j = t2.col(line_stride(p))
        y = t2.med[:, j]
        ax.fill_between(t2.sizes, t2.lo[:, j], t2.hi[:, j], color=COL[p], alpha=0.25, lw=0,
                        label="FY min-max of 3")
        ax.plot(t2.sizes, y, "-o", ms=2.5, color=COL[p], label="Fisher-Yates median")
        ax.plot(t1.sizes, t1.med[:, j], "--", color="k", lw=0.8, label="Sattolo median")
        for name, b in PLATFORMS[p]["spec"]:
            ax.axvline(b, color="gray", ls=":", lw=1)
            ax.text(b, 0.97, f" {name} {fmt_size(b)}", rotation=90, va="top", ha="right", fontsize=7,
                    color="dimgray", transform=ax.get_xaxis_transform())
        for a, b, r in detect(t2.sizes, y, thr):
            ax.axvspan(a, b, color="red", alpha=0.12)
            rows_b.append((p, a, b, r))
        log2_ticks(ax, t2.sizes)
        ax.set_yscale("log")
        ax.set_title(PLATFORMS[p]["name"])
        ax.set_ylabel("ns / access")
        if k == 0:
            ax.legend(fontsize=7, loc="center left")
        # level latencies (plateaus between spec sizes)
        spec = PLATFORMS[p]["spec"]
        edges = [0] + [b for _, b in spec] + [1 << 40]
        names = [n for n, _ in spec] + ["DRAM"]
        for n, lo_, hi_ in zip(names, edges[:-1], edges[1:]):
            if n == "DRAM":
                v = level_latency(t2.sizes, y, 128 << 20, 1 << 40)
                rng = "128M-256M"
            else:
                lo2 = max(lo_ * 2, 5120) if lo_ else 5120
                hi2 = hi_ // 2 if n != spec[0][0] else hi_ // 2
                v = level_latency(t2.sizes, y, lo2, hi2)
                rng = f"{fmt_size(lo2)}-{fmt_size(hi2)}"
            rows_l.append((p, n, rng, v))
    axs[5].axis("off")
    axs[5].text(0, 0.9, "gray dotted = vendor spec size\nred band = detected step\n"
                f"(ratio between neighbouring sizes >= {thr})\n"
                "x axis: 4 points per octave", va="top", fontsize=10)
    fig.suptitle("Capacity: shuffled pointer chase at line stride (one node per line)", fontsize=12)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "F3_capacity_grid.png"))
    plt.close(fig)


# ---------------------------------------------------------------- F4 prefetch
def prefetch(D, rows):
    fig, axs = plt.subplots(1, 5, figsize=(20, 4), sharey=True)
    for ax, p in zip(axs, ORDER):
        t0, t2 = D[(p, 0)], D[(p, 2)]
        j = t0.col(line_stride(p))
        ax.plot(t2.sizes, t2.med[:, j], "-", color=COL[p], label="shuffled (FY)")
        ax.plot(t0.sizes, t0.med[:, j], "-", color="k", label="sequential")
        ax.plot(t0.sizes, t0.med[:, 0], ":", color="gray", label="sequential stride 1 (8 B)")
        log2_ticks(ax, t0.sizes)
        ax.set_yscale("log")
        ax.set_title(f"{PLATFORMS[p]['name']}\nstride {PLATFORMS[p]['line']} B", fontsize=9)
        r = t2.med[-1, j] / t0.med[-1, j]
        ax.text(0.02, 0.96, f"256M: {t0.med[-1, j]:.1f} vs {t2.med[-1, j]:.0f} ns\n= {r:.0f}x",
                transform=ax.transAxes, va="top", fontsize=8)
        rows.append((p, t0.med[-1, j], t2.med[-1, j], r, t0.med[-1, 0]))
    axs[0].set_ylabel("ns / access")
    axs[0].legend(fontsize=7, loc="center left")
    fig.suptitle("Prefetcher effect: same footprint, sequential vs random order", fontsize=12)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "F4_prefetch.png"))
    plt.close(fig)


# ---------------------------------------------------------------- F5 stride slices
def stride_slices(D):
    fig, axs = plt.subplots(2, 5, figsize=(20, 7))
    for k, p in enumerate(ORDER):
        t0, t2 = D[(p, 0)], D[(p, 2)]
        L1 = PLATFORMS[p]["spec"][0][1]
        picks = [L1 // 2, L1 * 4, t0.sizes[-1]]
        for row, (t, nm) in enumerate([(t2, "shuffled FY"), (t0, "sequential")]):
            ax = axs[row, k]
            for s, c in zip(picks, ["#999999", COL[p], "k"]):
                i = int(np.argmin(abs(t.sizes - s)))
                y = t.med[i] / t.med[i, 0]
                ax.plot(t.strides, y, "-o", ms=3, color=c,
                        label=f"{fmt_size(t.sizes[i])} ({t.med[i, 0]:.1f} ns @s1)")
            ax.axvline(line_stride(p), color="red", ls=":", lw=1)
            if line_stride(p) != 8:
                ax.axvline(8, color="orange", ls=":", lw=1)
            ax.set_xticks([1, 4, 8, 12, 16, 24, 32])
            ax.set_title(f"{PLATFORMS[p]['name']} - {nm}", fontsize=8)
            ax.legend(fontsize=7)
            if k == 0:
                ax.set_ylabel("latency / latency at stride 1")
            if row == 1:
                ax.set_xlabel("stride (x8 bytes); red = sysctl/lscpu line size")
    fig.suptitle("Latency vs stride at an L1 size, an L2-region size (4 x L1) and 256 MB (normalized to stride 1)",
                 fontsize=12)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "F5_stride_slices.png"))
    plt.close(fig)


# ---------------------------------------------------------------- F6/F7
def sattolo_fy(D, rows):
    fig, ax = plt.subplots(figsize=(9, 4))
    for p in ORDER:
        t1, t2 = D[(p, 1)], D[(p, 2)]
        r = t1.med / t2.med
        j = t1.col(line_stride(p))
        ax.plot(t1.sizes, r[:, j], "-", color=COL[p], label=PLATFORMS[p]["name"])
        rows.append((p, float(np.median(r)), float(np.percentile(abs(r - 1), 90)),
                     float(abs(r - 1).max())))
    ax.axhline(1, color="k", lw=0.8)
    log2_ticks(ax, D[("i7", 1)].sizes)
    ax.set_ylabel("Sattolo / Fisher-Yates (median)")
    ax.set_title("Mode 1 vs mode 2 at line stride - single cycle vs random permutation")
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "F6_sattolo_vs_fy.png"))
    plt.close(fig)


def spread(D, rows):
    fig, axs = plt.subplots(3, 5, figsize=(20, 9), sharex=True, sharey=True)
    for c, p in enumerate(ORDER):
        for m in MODES:
            t = D[(p, m)]
            sp = (t.hi - t.lo) / t.med
            ax = axs[m, c]
            im = ax.imshow(sp.T, aspect="auto", origin="lower", vmin=0, vmax=0.3, cmap="magma_r")
            ax.set_yticks(range(len(t.strides))[::3])
            ax.set_yticklabels(t.strides[::3])
            xt = [i for i, s in enumerate(t.sizes) if (s & (s - 1)) == 0 and int(np.log2(s)) % 3 == 0]
            ax.set_xticks(xt)
            ax.set_xticklabels([fmt_size(t.sizes[i]) for i in xt], fontsize=7)
            if m == 0:
                ax.set_title(PLATFORMS[p]["name"], fontsize=9)
            if c == 0:
                ax.set_ylabel(f"mode {m} {MODES[m]}\nstride")
            rows.append((p, m, float(np.median(sp)), float((sp > 0.10).mean() * 100),
                         float(sp.max())))
    fig.colorbar(im, ax=axs, shrink=0.6, label="(max - min) / median over 3 runs")
    fig.suptitle("Run-to-run spread (why we use the median)", fontsize=12)
    fig.savefig(os.path.join(FIG, "F7_spread.png"))
    plt.close(fig)


def apple_seq(D):
    fig, ax = plt.subplots(figsize=(9, 4))
    for p, ls in [("m1", "-"), ("m3", "-")]:
        t = D[(p, 0)]
        for j, a in zip([0, 1, 3], [1.0, 0.6, 0.35]):
            ax.plot(t.sizes, t.med[:, j], ls, color=COL[p], alpha=a,
                    label=f"{p.upper()} seq stride {t.strides[j] * 8} B")
    ax.axhline(D[("m3", 2)].med[0, 0], color="gray", ls=":", lw=1)
    ax.text(5120, D[("m3", 2)].med[0, 0] * 1.03, "M3 L1 hit latency (shuffled, small array)",
            fontsize=7, color="gray")
    log2_ticks(ax, D[("m1", 0)].sizes)
    ax.set_ylabel("ns / access (median)")
    ax.set_ylim(0, 2.2)
    ax.set_title("Sequential pointer chase on Apple: M3 goes BELOW the L1 latency (M1 does not)")
    ax.legend(fontsize=7, ncol=2)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "F8_apple_seq.png"))
    plt.close(fig)


# ---------------------------------------------------------------- appendix tables (markdown)
def appendix_tables(D):
    """Data tables for the reports -> out/appendix_tables.md (headings in English)."""
    L = []
    w = L.append
    sizes = D[("i7", 2)].sizes

    w("### A1. Shuffled (Fisher-Yates), stride = line size: median ns [min-max of 3 runs]\n")
    w("| size | " + " | ".join(PLATFORMS[p]["name"] for p in ORDER) + " |")
    w("|---:|" + "---:|" * len(ORDER))
    for i, s in enumerate(sizes):
        cells = []
        for p in ORDER:
            t = D[(p, 2)]
            j = t.col(line_stride(p))
            cells.append(f"{t.med[i, j]:.2f} [{t.lo[i, j]:.2f}-{t.hi[i, j]:.2f}]")
        w(f"| {fmt_size(s)} | " + " | ".join(cells) + " |")

    w("\n### A2. Sequential (mode 0): median ns at stride 8 B / stride = line size\n")
    w("| size | " + " | ".join(PLATFORMS[p]["name"] for p in ORDER) + " |")
    w("|---:|" + "---:|" * len(ORDER))
    for i, s in enumerate(sizes):
        cells = []
        for p in ORDER:
            t = D[(p, 0)]
            j = t.col(line_stride(p))
            cells.append(f"{t.med[i, 0]:.2f} / {t.med[i, j]:.2f}")
        w(f"| {fmt_size(s)} | " + " | ".join(cells) + " |")

    w("\n### A3. Memory mountain data (median ns), every 4th size, strides 1-16 (x8 B)\n")
    picks = [i for i, s in enumerate(sizes) if (s & (s - 1)) == 0 and int(np.log2(s)) % 2 == 1]
    for p in ORDER:
        for m in (0, 2):
            t = D[(p, m)]
            w(f"\n**{PLATFORMS[p]['name']} - mode {m} ({MODES[m]})**\n")
            w("| size \\ stride | " + " | ".join(str(v) for v in t.strides[:16]) + " |")
            w("|---:|" + "---:|" * 16)
            for i in picks:
                w(f"| {fmt_size(sizes[i])} | " + " | ".join(f"{v:.1f}" if v >= 10 else f"{v:.2f}"
                                                           for v in t.med[i, :16]) + " |")

    w("\n### A4. Apple M3 vs M1, sequential, every run (run1/run2/run3, ns)\n")
    t, u = D[("m3", 0)], D[("m1", 0)]
    w("| size | M3 8 B | M3 16 B | M3 24 B | M3 32 B | M1 8 B |")
    w("|---:|---|---|---|---|---|")
    for i, s in enumerate(sizes):
        if i % 2:
            continue
        cells = ["/".join(f"{t.ns[r, i, j]:.2f}" for r in range(3)) for j in range(4)]
        cells.append("/".join(f"{u.ns[r, i, 0]:.2f}" for r in range(3)))
        w(f"| {fmt_size(s)} | " + " | ".join(cells) + " |")
    below = int((t.ns < 0.8).sum())
    w(f"\nCells below 0.8 ns: M3 {below} of {t.ns.size}, M1 {int((u.ns < 0.8).sum())} of {u.ns.size}.")
    by = (t.ns < 0.8).sum(axis=(0, 1))
    w("M3 cells below 0.8 ns by stride (x8 B): "
      + ", ".join(f"{s}:{c}" for s, c in zip(t.strides, by) if c) + ".")

    with open(os.path.join(OUT, "appendix_tables.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--thr", type=float, default=1.3, help="step ratio for boundary detection")
    a = ap.parse_args()
    D = load_all()

    lines = []
    w = lines.append
    w("Cache Break analysis summary (median of 3 runs)\n")
    w("Input files:")
    for (p, m), t in D.items():
        w(f"  {p:6s} m{m}  {os.path.relpath(t.file, os.path.dirname(HERE))}  "
          f"total_seconds={t.meta.get('total_seconds', '?')}  load_start={t.meta.get('loadavg_start', '?')}")

    for p in ORDER:
        mountain(D, p)
    mountain_grid(D)

    rb, rl = [], []
    capacity(D, a.thr, rb, rl)
    w(f"\nDetected steps (shuffled FY, line stride, ratio >= {a.thr}; cluster -> first):")
    w(f"  {'platform':8s} {'last fast':>10s} {'first slow':>10s} {'ratio':>6s}")
    for p, x, y, r in rb:
        w(f"  {p:8s} {fmt_size(x):>10s} {fmt_size(y):>10s} {r:6.2f}")
    w("\nSpec sizes:")
    for p in ORDER:
        w(f"  {p:8s} " + ", ".join(f"{n} {fmt_size(b)}" for n, b in PLATFORMS[p]["spec"]))
    w("\nLevel latency (median of FY line-stride values inside the size range):")
    for p, n, rng, v in rl:
        w(f"  {p:8s} {n:5s} {rng:>14s}  {v:7.2f} ns")

    rp = []
    prefetch(D, rp)
    w("\nPrefetcher effect at 256 MB, line stride:")
    for p, s, f, r, s1 in rp:
        w(f"  {p:8s} seq {s:6.2f} ns   FY {f:7.2f} ns   ratio {r:5.1f}x   (seq stride 8 B: {s1:.2f} ns)")

    stride_slices(D)

    rs = []
    sattolo_fy(D, rs)
    w("\nSattolo / Fisher-Yates ratio (all sizes x strides):")
    for p, med, p90, mx in rs:
        w(f"  {p:8s} median {med:.4f}   90th pct |r-1| {p90 * 100:5.1f}%   max |r-1| {mx * 100:5.1f}%")

    rsp = []
    spread(D, rsp)
    w("\nRun-to-run spread (max-min)/median:")
    for p, m, med, frac, mx in rsp:
        w(f"  {p:8s} m{m}  median {med * 100:5.2f}%   cells >10%: {frac:5.1f}%   max {mx * 100:6.1f}%")

    apple_seq(D)
    appendix_tables(D)

    with open(os.path.join(OUT, "summary.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    with open(os.path.join(OUT, "boundaries.csv"), "w", encoding="utf-8") as f:
        f.write("platform,last_fast_bytes,first_slow_bytes,ratio\n")
        for p, x, y, r in rb:
            f.write(f"{p},{x},{y},{r:.3f}\n")
    with open(os.path.join(OUT, "levels.csv"), "w", encoding="utf-8") as f:
        f.write("platform,level,size_range,ns\n")
        for p, n, rng, v in rl:
            f.write(f"{p},{n},{rng},{v:.3f}\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
