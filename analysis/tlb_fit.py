# TLB model check (review 2/3, 2026-12-10). Run from project root: uv run --with numpy python analysis/tlb_fit.py
import sys; sys.path.insert(0, "analysis")
from cb_data import *
D = load_all()
# model: latency = base + P * miss, miss = 1 - E/N (N = pages touched = size/page), random access, fully-assoc LRU TLB
for p, E, page, base_rng, rng, ghz in [("i7", 96, 4096, (96<<10, 320<<10), (448<<10, 1<<20), 5.0),
                                     ("m1", 160, 16384, (512<<10, 2<<20), (3<<20, 8<<20), 3.2)]:
    t = D[(p, 2)]; j = t.col(PLATFORMS[p]["line"]//8); y = t.med[:, j]; S = t.sizes
    b = np.median(y[(S >= base_rng[0]) & (S <= base_rng[1])])
    print(f"\n{p}: E={E} x {page//1024}K = reach {fmt_size(E*page)}, base(L2 plateau)={b:.2f} ns")
    print("  size   pages  miss   y      y-base  (y-base)/miss")
    for i, s in enumerate(S):
        if rng[0] <= s <= rng[1]:
            N = s / page; m = 1 - E / N
            print(f"  {fmt_size(s):>5} {N:6.0f} {m:5.2f} {y[i]:6.2f}  {y[i]-b:5.2f}   {(y[i]-b)/m:5.2f} ns = {(y[i]-b)/m*ghz:4.1f} cyc@{ghz}GHz")

# ---- F9 figure (2026-12-10): model fit for i7 / M1 + CLEAR per-run THP experiment ----
# run: uv run --with numpy --with matplotlib python analysis/tlb_fit.py
import os
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, FixedLocator

COL = {"i7": "#2a6fdb", "clear": "#7b3fbf", "m1": "#9a8a00"}
plt.rcParams.update({"figure.dpi": 110, "savefig.dpi": 150, "font.size": 9, "axes.grid": True, "grid.alpha": 0.3})
sfmt = FuncFormatter(lambda v, _: fmt_size(int(round(v))))

def xaxis(ax, lo, hi):
    ax.set_xscale("log", base=2)
    tk = [1 << k for k in range(0, 40) if lo <= (1 << k) <= hi]
    ax.xaxis.set_major_locator(FixedLocator(tk)); ax.xaxis.set_major_formatter(sfmt)
    ax.set_xlim(lo, hi)

fig, axs = plt.subplots(1, 3, figsize=(15, 4.6))
CFG = [("i7", 96, 4096, (96 << 10, 320 << 10), (448 << 10, 768 << 10), (128 << 10, 2 << 20), 5.0, "a"),
       ("m1", 160, 16384, (512 << 10, 2 << 20), (3 << 20, 6 << 20), (512 << 10, 16 << 20), 3.2, "b")]
for ax, (p, E, page, brng, frng, xr, ghz, tag) in zip(axs, CFG):
    t = D[(p, 2)]; j = t.col(PLATFORMS[p]["line"] // 8); S = t.sizes
    y, lo, hi = t.med[:, j], t.lo[:, j], t.hi[:, j]
    b = np.median(y[(S >= brng[0]) & (S <= brng[1])])
    reach = E * page
    fit = (S >= frng[0]) & (S <= frng[1])
    pm = (y[fit] - b) / (1 - E / (S[fit] / page))
    P = np.median(pm)
    sel = (S >= xr[0]) & (S <= xr[1])
    ax.fill_between(S[sel], lo[sel], hi[sel], color=COL[p], alpha=0.25, lw=0, label="FY min-max of 3 runs")
    ax.plot(S[sel], y[sel], "o", ms=4, color=COL[p], label="FY median (measured)")
    xs = np.geomspace(xr[0], xr[1], 400)
    model = np.where(xs <= reach, b, b + P * (1 - E / (xs / page)))
    ax.plot(xs, model, "-", color="k", lw=1.2, label=f"model: {b:.2f} + P(1-E/N), P={P:.2f} ns")
    ax.axvspan(frng[0], frng[1], color="green", alpha=0.08, label="fit range")
    ax.axvline(reach, color="gray", ls=":", lw=1)
    ax.text(reach, 0.03, f"L1 DTLB reach  {E}x{page//1024}K = {fmt_size(reach)}", rotation=90, va="bottom", ha="right",
            fontsize=7, color="dimgray", transform=ax.get_xaxis_transform())
    ax.text(0.02, 0.97, f"per-miss cost in fit range:\n{pm.min():.1f}-{pm.max():.1f} ns "
            f"(~{pm.min()*ghz:.0f}-{pm.max()*ghz:.0f} cyc @ {ghz} GHz)", transform=ax.transAxes, fontsize=8, va="top",
            bbox=dict(fc="white", ec="0.7", alpha=0.9))
    xaxis(ax, *xr)
    ax.set_ylim(b * 0.85, min(hi[sel].max() * 1.05, b * 2.6))
    ax.set_title(f"({tag}) {PLATFORMS[p]['name']}: FY, stride {PLATFORMS[p]['line']} B")
    ax.set_xlabel("array size"); ax.set_ylabel("ns / access")
    ax.legend(fontsize=7, loc="upper left", bbox_to_anchor=(0, 0.84))

ax = axs[2]
for m, ls, nm in [(2, "-", "FY"), (1, "--", "Sattolo")]:
    t = D[("clear", m)]; j = t.col(8); S = t.sizes
    sel = (S >= 512 << 10) & (S <= 16 << 20)
    for r in range(t.ns.shape[0]):
        ax.plot(S[sel], t.ns[r, sel, j], ls, marker="o", ms=2.5, lw=1,
                color=["#7b3fbf", "#c2410c", "#2a9d8f"][r], label=f"{nm} run {r+1}")
ax.axvspan(1.5 * (1 << 20), 3.5 * (1 << 20), color="orange", alpha=0.12, label="runs split (1.5M-3.5M)")
t = D[("clear", 2)]; j = t.col(8); i = int(np.where(t.sizes == int(2.5 * (1 << 20)))[0][0])
a_, b_ = t.ns[:, i, j].max(), t.ns[:, i, j].min()
ax.annotate("", xy=(2.5 * (1 << 20), b_), xytext=(2.5 * (1 << 20), a_), arrowprops=dict(arrowstyle="<->", color="k"))
ax.text(2.6 * (1 << 20), (a_ + b_) / 2, f" {a_ - b_:.1f} ns", va="center", fontsize=8)
xaxis(ax, 512 << 10, 16 << 20)
ax.set_title("(c) Xeon E5-2640 v4 (CLEAR, THP=always): every run, 64 B")
ax.set_xlabel("array size"); ax.set_ylabel("ns / access")
ax.legend(fontsize=6.5, ncol=2, loc="lower left")
fig.suptitle("F9  TLB: miss-count model (a, b) and 4K-vs-2M page runs on CLEAR (c)", fontsize=12)
fig.tight_layout()
out = os.path.join("analysis", "figs", "F9_tlb.png"); fig.savefig(out); print("saved", out)
