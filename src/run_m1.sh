#!/usr/bin/env bash
# =============================================================================
# run_m1.sh - Apple M1 MacBook (macOS)
#
#   bash run_m1.sh                # default set A (recommended)
#   bash run_m1.sh --dry-run      # show what would run
#
# Before running:
#   - power adapter connected, other apps closed
#   - run in Terminal with the window in front (no 'nice', no background):
#     macOS cannot pin a core, and background work tends to go to E-cores
#   - Xcode command line tools installed (gcc = Apple clang):  xcode-select --install
# 'caffeinate -i' keeps the Mac awake during the run.
# Expected time: set A about 1-1.2 h.
# NOTE: the macOS parts of the C code (sysctl) were not tested on a Mac:
#       after the first run, check that the '# hw.*' lines appear in the CSV.
# Keep this file, run_common.sh and the two .c files in the same folder.
# =============================================================================
LABEL=m1
DEFAULT_SET=A
EXPECT_CPU=0            # macOS reports no core number (cpu column = -1)
if command -v caffeinate >/dev/null 2>&1; then PIN="caffeinate -i"; else PIN=""; fi

if [ "$(uname -s)" != "Darwin" ]; then
  echo "note: this is not macOS ($(uname -s)); use the script for your platform"
fi

platform_specs() {
  echo "## sw_vers"; sw_vers 2>/dev/null
  echo "## cpu"; sysctl -n machdep.cpu.brand_string 2>/dev/null
  echo "## sysctl hw"; sysctl hw 2>/dev/null
  echo "## power"; pmset -g batt 2>/dev/null
}

# after each run: the macOS-only header lines should be present
platform_check() {
  f=$(ls -t results/*.csv 2>/dev/null | head -1)
  [ -n "$f" ] || return 0
  if grep -q '^# hw.l1dcachesize' "$f"; then
    say "    macOS cache lines recorded: $(grep -c '^# hw\.' "$f")"
  else
    warn "no '# hw.*' lines in $f - the sysctl part did not work; send the CSV header to the team"
  fi
}

. "$(dirname "$0")/run_common.sh"
