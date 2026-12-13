# Cache Break — Measuring Memory Mountains Across Architectures

ELEC 554 (Computer Systems Architecture), Rice University, Fall 2026 — team project.
(Team member: Seunghwan Shin, Bonnie Wu, Kevin Zheng)

We measure the **latency memory mountain** (array size × stride, CSAPP 3e §6.6.1) with a
pointer-chasing micro-benchmark on several CPUs. From it we read cache capacities (temporal
locality), cache-line effects (spatial locality) and the effect of the hardware prefetcher by
comparing a **sequential** chain with a **shuffled** (random single-cycle) chain.

This repository holds the benchmark code, the raw results from every platform, the analysis
scripts and the figures used in the reports.

## Platforms

| Label   | Machine                         | ISA     | L1d   | L2      | L3     | Line  |
|---------|---------------------------------|---------|-------|---------|--------|-------|
| `i7`    | Intel Core i7-13700H laptop (WSL2, Ubuntu 22.04) | x86-64  | 48 KB | 1.25 MB | 24 MB  | 64 B  |
| `clear` | Intel Xeon E5-2640 v4 server (2-socket NUMA)   | x86-64  | 32 KB | 256 KB  | 25 MB  | 64 B  |
| `rpi5`  | Raspberry Pi 5 (Cortex-A76)     | AArch64 | 64 KB | 512 KB  | 2 MB   | 64 B  |
| `m3`    | Apple M3 iMac (P-core values)   | AArch64 | 128 KB| 16 MB   | —      | 128 B |
| `m1`    | Apple M1 MacBook Pro (supplementary) | AArch64 | 128 KB| 12 MB | —      | 128 B |

The final report compares the first four platforms; the M1 data is used only as a supplementary
comparison with the M3 (appendix).

## Repository layout

```
src/                       benchmark sources and run scripts
  check_size_with_shuffle_edit.c          original course code (unchanged, for reference)
  check_size_with_shuffle_edit_v2.c       memory-mountain version (full accuracy)
  check_size_with_shuffle_edit_v2_fast.c  same + fewer timing trials for large sizes
  run_common.sh                           shared steps (specs, compile, run, checks, log)
  run_i7_wsl.sh  run_clear.sh  run_rpi5.sh  run_m1.sh   per-platform wrappers
results-data/results-<platform>/   raw results
  <label>_m<mode>_<time>.csv       one file per mode (0 = sequential, 1 = Sattolo, 2 = Fisher-Yates)
  spec_<label>_<time>.txt          system information recorded before the run
  run_<label>_<time>.log           run log (commands, checks, timings)
analysis/                  full analysis
  cb_data.py               data loader (median of 3 runs, min–max spread)
  analyze.py               figures F1–F8 and tables in analysis/out/
  tlb_fit.py               TLB-miss model check, figure F9
  figs/  out/              generated figures and tables
final-report/
  ELEC554_Project_Cache-Break_Final-report.pdf   final report
  figs/make_figs.py        figures used in the final report (PNG + PDF)
  figs/*.png, *.pdf        generated figures
  scripts/res_nums.py      prints the numbers quoted in the Results section
midterm-report/
  ELEC554_Project_Cache-Break_Midterm-report.pdf midterm report
  Fig/                     midterm report figures
```

**Reports:** [Final report (PDF)](final-report/ELEC554_Project_Cache-Break_Final-report.pdf) ·
[Midterm report (PDF)](midterm-report/ELEC554_Project_Cache-Break_Midterm-report.pdf)

## What changed from the original code

`check_size_with_shuffle_edit_v2.c` keeps the structure and the pointer-chasing core loop
(`next = *next`) of the original course code. Each change is tagged `[v2-Ex]` in the source and
documented in the header comment:

| Tag   | Change |
|-------|--------|
| E0    | `volatile` sink so that `-O2` cannot delete the timed loops (the original guard did not prevent it) |
| E1    | stride sweep: 1–16, 24, 32 elements (8 B each) |
| E2    | accesses = max(1 M, 2 × nodes) and one warm-up lap, so large arrays are fully traversed |
| E3    | CSV output with `ns_per_access` |
| E4    | mode from the command line: 0 sequential, 1 shuffled, 2 shuffled |
| E5    | portable xorshift64 RNG with a seed (same shuffle on every platform) |
| E5b   | mode 1 = Sattolo (what the original code actually does), mode 2 = true Fisher-Yates |
| E6    | whole size × stride sweep repeated 3 times (`run` column) |
| E7    | CSV saved automatically with a `#` system-information header and `cpu` column |
| E8    | `_fast` only: fewer timing trials for large sizes (4th argument, default 3) |

Sizes run from 5 KB to 256 MB (64 sizes), giving 64 × 18 strides × 3 runs = 3456 rows per file.

## Running the benchmark

Requirements: Linux or macOS, `gcc` (on macOS `gcc` is Apple clang), bash.

```bash
cd src
bash run_i7_wsl.sh C            # or run_clear.sh / run_rpi5.sh / run_m1.sh
bash run_i7_wsl.sh --dry-run    # show what would run
```

Run sets (`run_common.sh`):

| Set | Runs | Note |
|-----|------|------|
| A   | mode 0 (v2) + modes 1, 2 (fast, 3 trials) | recommended, faster |
| B   | mode 0 (v2) + mode 1 (fast, 3 trials)     | minimum |
| C   | modes 0, 1, 2 all with v2                  | full accuracy |
| D   | set A + mode 1 with v2                     | checks fast against v2 |

The data in this repository used **set C** on `i7`, `clear`, `rpi5` and `m3`, and **set A** on `m1`.
A full set C takes about 2–3.5 h per platform. For the M3 we used a copy of `run_m1.sh` with
`LABEL=m3` (`sed 's/LABEL=m1/LABEL=m3/' run_m1.sh > run_m3.sh`).

The programs can also be run directly:

```bash
gcc -O2 -Wall -o check_v2 check_size_with_shuffle_edit_v2.c -lm
./check_v2 [mode 0|1|2] [seed, 0 = default] [label]
./check_v2_fast [mode] [seed] [label] [large_trials]
```

CSV columns: `size_bytes, runtime_s, shuffle, stride_elems, stride_bytes, nodes, iters,
ns_per_access, run, cpu` (`_fast` adds `trials`).

## Reproducing the analysis and figures

Requirements: Python 3.10+, `numpy`, `matplotlib`. Run every command from the repository root.

```bash
pip install numpy matplotlib

python analysis/analyze.py                  # analysis/figs/F1–F8, analysis/out/*
python analysis/tlb_fit.py                  # analysis/figs/F9_tlb.png
python final-report/figs/make_figs.py       # final-report/figs/*.png, *.pdf
python final-report/scripts/res_nums.py .   # numbers quoted in the report
```

With [uv](https://docs.astral.sh/uv/): `uv run --with numpy --with matplotlib python analysis/analyze.py`.

The representative value of each point is the **median of the 3 runs**; the spread is shown as
the min–max range (single-run outliers were almost always slower, so mean ± sd was not used).

## Notes on the data

- Host names and user paths in the `spec`, `log` and CSV headers were replaced with platform
  labels before publishing. Measurement rows are unchanged.
- The Raspberry Pi had no network access (no NTP), so its file dates are about one month behind.
- `clear` has transparent huge pages set to `always`; `i7` (WSL2) uses `madvise`. This affects the
  TLB behaviour at large sizes (see `analysis/tlb_fit.py`).

## References

- R. E. Bryant and D. R. O'Hallaron, *Computer Systems: A Programmer's Perspective*, 3rd ed., §6.6.1 "The Memory Mountain".
- J. L. Hennessy and D. A. Patterson, *Computer Architecture: A Quantitative Approach*, 6th ed.
- S. Sattolo, "An algorithm to generate a random cyclic permutation," *Inf. Process. Lett.*, 1986.
- D. E. Knuth, *The Art of Computer Programming, Vol. 2: Seminumerical Algorithms*.
