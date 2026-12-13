#!/usr/bin/env bash
# =============================================================================
# run_i7_wsl.sh - Intel i7-13700H laptop, inside WSL2 (Ubuntu)
#
#   bash run_i7_wsl.sh            # default set D (= A + validation run)
#   bash run_i7_wsl.sh A          # recommended set only
#   bash run_i7_wsl.sh --dry-run  # show what would run
#
# Before running (cannot be checked from inside WSL):
#   - laptop plugged in, Windows power mode "Best performance"
#   - close other Windows programs (browser, chat, ...)
#   - do not let Windows sleep (Settings > Power > Screen and sleep: Never)
# Expected time: set A about 1-1.2 h, set D about 2.5 h.
# Keep this file, run_common.sh and the two .c files in the same folder.
# =============================================================================
LABEL=i7
PIN="taskset -c 0"     # CPU 0 is normally a P-core; confirmed afterwards by the L1 step at 48 KB
DEFAULT_SET=D          # D = A + mode 1 with v2 (validation of fast t3), only on this platform
EXPECT_CPU=1

if ! uname -r | grep -qi microsoft; then
  echo "note: this does not look like WSL ($(uname -r)); continuing anyway"
fi
command -v taskset >/dev/null 2>&1 || { echo "taskset not found (sudo apt install util-linux)"; exit 1; }

platform_specs() {
  echo "## /proc/version"; cat /proc/version
  echo "## nproc"; nproc
  echo "## cpu0 caches"
  for d in /sys/devices/system/cpu/cpu0/cache/index*; do
    echo "L$(cat "$d/level") $(cat "$d/type") $(cat "$d/size") line=$(cat "$d/coherency_line_size")"
  done
}
platform_check() { :; }

. "$(dirname "$0")/run_common.sh"
