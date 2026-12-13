#!/usr/bin/env bash
# =============================================================================
# run_clear.sh - CLEAR server (2x Xeon E5-2640 v4, 2 NUMA nodes), shared machine
#
#   1. pick an idle node from the load table shown at login, and ssh to it
#   2. start it so it survives a dropped connection:
#        nohup bash run_clear.sh A > /dev/null 2>&1 &
#      progress:   tail -f run_clear_*.log      (Ctrl+C stops watching only)
#   3. or check first:  bash run_clear.sh --dry-run
#
# Expected time: set A about 1-1.5 h.
# Keep this file, run_common.sh and the two .c files in the same folder.
# =============================================================================
LABEL=clear
DEFAULT_SET=A
EXPECT_CPU=1

# Pin to CPU 0 (a core of NUMA node 0) and keep memory on node 0, so every
# access stays on the local socket. --physcpubind pins ONE core; --cpunodebind
# would allow any of node 0's 20 logical CPUs and the run could move between them.
if command -v numactl >/dev/null 2>&1; then
  PIN="numactl --physcpubind=0 --membind=0"
else
  PIN="taskset -c 0"   # first-touch puts memory on the node of CPU 0 (node 0)
  echo "note: numactl not found, using taskset -c 0"
fi

# Warn if the node is busy (other users share L3 and memory bandwidth).
load1=$(cut -d' ' -f1 /proc/loadavg 2>/dev/null)
if [ -n "$load1" ] && awk "BEGIN{exit !($load1 > 2.0)}"; then
  echo "WARNING: 1-minute load is $load1 on $(hostname) - consider another node or a quieter time"
fi
if [ -t 1 ]; then
  echo "tip: this run takes about an hour; to survive a dropped connection use"
  echo "     nohup bash $0 $* > /dev/null 2>&1 &"
fi

platform_specs() {
  echo "## host"; hostname
  echo "## numactl --hardware"; numactl --hardware 2>/dev/null || echo "(numactl not available)"
  echo "## cpu0 caches"
  for d in /sys/devices/system/cpu/cpu0/cache/index*; do
    echo "L$(cat "$d/level") $(cat "$d/type") $(cat "$d/size") line=$(cat "$d/coherency_line_size")"
  done
  echo "## cpufreq"; cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null
  echo "## users / load"; uptime
}

platform_check() { say "    load now: $(cat /proc/loadavg)"; }

. "$(dirname "$0")/run_common.sh"
