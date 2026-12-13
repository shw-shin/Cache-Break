"""Cache Break - data loader (ELEC554).

Reads every results-<platform>/<label>_m<mode>*.csv produced by
check_size_with_shuffle_edit_v2(_fast).c and returns tidy numpy tables.

Representative value = MEDIAN of the 3 runs; spread = MIN..MAX (team decision 2026-12-07).
"""
from __future__ import annotations

import glob
import os
import re
from dataclasses import dataclass, field

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODE = os.path.join(ROOT, "results-data")

# folder -> (display name, line size in bytes, spec caches [(name, bytes)], set used)
PLATFORMS = {
    "i7":    dict(folder="results-i7",    name="Intel i7-13700H (WSL2)", line=64,
                  spec=[("L1d", 48 << 10), ("L2", 1280 << 10), ("L3", 24 << 20)], set="C"),
    "clear": dict(folder="results-clear", name="Xeon E5-2640 v4 (CLEAR)", line=64,
                  spec=[("L1d", 32 << 10), ("L2", 256 << 10), ("L3", 25 << 20)], set="C"),
    "rpi5":  dict(folder="results-rpi",   name="Raspberry Pi 5 (Cortex-A76)", line=64,
                  spec=[("L1d", 64 << 10), ("L2", 512 << 10), ("L3", 2 << 20)], set="C"),
    "m3":    dict(folder="results-m3",    name="Apple M3 (iMac)", line=128,
                  spec=[("L1d", 128 << 10), ("L2", 16 << 20)], set="C"),
    "m1":    dict(folder="results-m1",    name="Apple M1 (MacBook Pro)", line=128,
                  spec=[("L1d", 128 << 10), ("L2", 12 << 20)], set="A"),
}
ORDER = ["i7", "clear", "rpi5", "m3", "m1"]
MODES = {0: "sequential", 1: "Sattolo", 2: "Fisher-Yates"}


@dataclass
class Table:
    platform: str
    mode: int
    file: str
    meta: dict = field(default_factory=dict)
    sizes: np.ndarray = None      # (S,)
    strides: np.ndarray = None    # (T,) in elements (x8 bytes)
    ns: np.ndarray = None         # (R, S, T) runs x sizes x strides
    iters: np.ndarray = None      # (S, T)

    @property
    def med(self):
        return np.median(self.ns, axis=0)

    @property
    def lo(self):
        return self.ns.min(axis=0)

    @property
    def hi(self):
        return self.ns.max(axis=0)

    def col(self, stride_elems):
        j = int(np.where(self.strides == stride_elems)[0][0])
        return j


def _read(path):
    meta, rows, header = {}, [], None
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line:
                continue
            if line.startswith("#"):
                m = re.match(r"#\s*([\w.]+):\s*(.*)", line)
                if m:
                    meta.setdefault(m.group(1), m.group(2))
                continue
            if header is None:
                header = line.split(",")
                continue
            rows.append(line.split(","))
    return meta, header, rows


def load(platform: str, mode: int) -> Table:
    p = PLATFORMS[platform]
    pat = os.path.join(CODE, p["folder"], f"*_m{mode}_*.csv")
    files = sorted(glob.glob(pat))
    assert len(files) == 1, (pat, files)
    meta, header, rows = _read(files[0])
    ix = {h: i for i, h in enumerate(header)}
    size = np.array([int(r[ix["size_bytes"]]) for r in rows])
    stride = np.array([int(r[ix["stride_elems"]]) for r in rows])
    run = np.array([int(r[ix["run"]]) for r in rows])
    ns = np.array([float(r[ix["ns_per_access"]]) for r in rows])
    it = np.array([int(r[ix["iters"]]) for r in rows])
    S, T, R = np.unique(size), np.unique(stride), np.unique(run)
    cube = np.full((len(R), len(S), len(T)), np.nan)
    iters = np.zeros((len(S), len(T)), dtype=np.int64)
    si = {v: i for i, v in enumerate(S)}
    ti = {v: i for i, v in enumerate(T)}
    ri = {v: i for i, v in enumerate(R)}
    for a, b, c, d, e in zip(run, size, stride, ns, it):
        cube[ri[a], si[b], ti[c]] = d
        iters[si[b], ti[c]] = e
    assert not np.isnan(cube).any(), f"missing cells in {files[0]}"
    return Table(platform, mode, files[0], meta, S, T, cube, iters)


def load_all():
    return {(p, m): load(p, m) for p in ORDER for m in MODES}


def fmt_size(b: int) -> str:
    if b >= 1 << 20:
        v = b / (1 << 20)
        return f"{v:g}M"
    v = b / 1024
    return f"{v:g}K"
