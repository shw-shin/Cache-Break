#!/usr/bin/env bash
# =============================================================================
# run_rpi5.sh - Raspberry Pi 5 (8 GB), Raspberry Pi OS 64-bit
#
#   bash run_rpi5.sh              # default set A (recommended)
#   bash run_rpi5.sh B            # minimum set
#   bash run_rpi5.sh --dry-run    # show what would run
#
# Before running:
#   - heatsink or active cooler fitted, official 27 W power supply
#   - run headless over SSH (no desktop session) if possible
#   - for a long run over SSH:  nohup bash run_rpi5.sh A > /dev/null 2>&1 &
#     (progress is in run_rpi5_<time>.log:  tail -f run_rpi5_*.log)
# Expected time: set A about 1.5-2 h.
# Keep this file, run_common.sh and the two .c files in the same folder.
# =============================================================================
LABEL=rpi5
PIN="taskset -c 0"
DEFAULT_SET=A
EXPECT_CPU=1

command -v taskset >/dev/null 2>&1 || { echo "taskset not found (sudo apt install util-linux)"; exit 1; }
case "$(uname -m)" in
  aarch64) ;;
  *) echo "note: not a 64-bit ARM OS ($(uname -m)); pointers may be 4 B - check stride_bytes" ;;
esac

platform_specs() {
  echo "## board"; tr -d '\0' < /proc/device-tree/model 2>/dev/null; echo
  echo "## cpu0 caches"
  for d in /sys/devices/system/cpu/cpu0/cache/index*; do
    [ -d "$d" ] && echo "L$(cat "$d/level") $(cat "$d/type") $(cat "$d/size") line=$(cat "$d/coherency_line_size" 2>/dev/null)"
  done
  echo "## cpufreq"; cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor /sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_max_freq 2>/dev/null
  if command -v vcgencmd >/dev/null 2>&1; then
    echo "## temperature / throttling before"; vcgencmd measure_temp; vcgencmd get_throttled
  fi
}

# after each run: was the CPU ever throttled (heat or power)?
platform_check() {
  command -v vcgencmd >/dev/null 2>&1 || return 0
  t=$(vcgencmd measure_temp); th=$(vcgencmd get_throttled)
  say "    $t, $th"
  case "$th" in *=0x0) ;; *) warn "throttling reported ($th): check cooling / power, results may be slower" ;; esac
}

. "$(dirname "$0")/run_common.sh"
