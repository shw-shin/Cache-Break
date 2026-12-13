#!/usr/bin/env bash
# =============================================================================
# run_common.sh - shared steps for the ELEC554 Cache Break runs.
# Do not run this file directly: run one of the platform scripts
#   run_i7_wsl.sh | run_rpi5.sh | run_clear.sh | run_m1.sh
# which set the variables below and then 'source' this file.
#
# Steps:  (1) record specs  (2) compile  (3) run the chosen set
#         (4) check every result file  (5) print a summary
# Everything printed is also saved in  run_<label>_<time>.log
#
# Variables set by the platform script:
#   LABEL        file-name label (i7, rpi5, clear, m1)
#   PIN          command prefix for every run: core pinning (taskset/numactl)
#                or, on macOS, caffeinate (no pinning there); "" = none
#   DEFAULT_SET  set used when none is given (A, B, C or D)
#   EXPECT_CPU   1 = the 'cpu' column must show a single core (Linux)
#   platform_specs   function: extra spec commands for this platform
#   platform_check   function: extra checks after each run (may be empty)
#
# Written for bash 3.2+ (macOS default) and Linux bash.
# =============================================================================

SRC_V2="${SRC_V2:-check_size_with_shuffle_edit_v2.c}"
SRC_FAST="${SRC_FAST:-check_size_with_shuffle_edit_v2_fast.c}"
EXPECT_ROWS="${EXPECT_ROWS:-3457}"   # 1 header + 1,152 points x 3 repeats
CFLAGS="-O2 -Wall"

usage() {
  cat <<EOF
usage: $0 [A|B|C|D] [--dry-run]
  A  mode 0 (v2) + mode 1 (fast t3) + mode 2 (fast t3)          recommended
  B  mode 0 (v2) + mode 1 (fast t3)                              minimum
  C  mode 0, 1, 2 all with v2 (10 trials everywhere)             full accuracy
  D  set A + mode 1 with v2 (checks fast t3 against v2)          validation
  --dry-run  print the commands without compiling or running
default set for this platform: ${DEFAULT_SET}
EOF
}

# ---------- arguments ----------
SET="$DEFAULT_SET"
DRY=0
for a in "$@"; do
  case "$a" in
    A|B|C|D|a|b|c|d) SET=$(echo "$a" | tr 'abcd' 'ABCD') ;;
    --dry-run) DRY=1 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "unknown argument: $a"; usage; exit 1 ;;
  esac
done

# Each run = "<binary> <mode> <large_trials or ->"
case "$SET" in
  A) RUNS="check_v2:0:- check_v2_fast:1:3 check_v2_fast:2:3" ;;
  B) RUNS="check_v2:0:- check_v2_fast:1:3" ;;
  C) RUNS="check_v2:0:- check_v2:1:- check_v2:2:-" ;;
  D) RUNS="check_v2:0:- check_v2_fast:1:3 check_v2_fast:2:3 check_v2:1:-" ;;
esac

# ---------- work in the folder that holds the scripts and sources ----------
cd "$(dirname "$0")" || exit 1
STAMP=$(date +%Y%m%d_%H%M%S)
LOG="run_${LABEL}_${STAMP}.log"
SPEC="spec_${LABEL}_${STAMP}.txt"
if [ "$DRY" -eq 0 ]; then
  exec > >(tee -a "$LOG") 2>&1
fi

say()  { echo "[$(date +%H:%M:%S)] $*"; }
warn() { echo "[$(date +%H:%M:%S)] WARNING: $*"; WARNINGS=$((WARNINGS+1)); }
WARNINGS=0
do_cmd() {   # print (to stderr, so it is logged even when stdout is discarded), then run unless --dry-run
  echo "  \$ $*" >&2
  if [ "$DRY" -eq 0 ]; then "$@"; fi
}

say "Cache Break run: label=${LABEL} set=${SET} $( [ "$DRY" -eq 1 ] && echo '(dry run)')"
say "folder: $(pwd)"
[ -n "$PIN" ] && say "run prefix: $PIN" || say "run prefix: none"
[ "$DRY" -eq 0 ] && say "log: $LOG"

# ---------- checks before starting ----------
for f in "$SRC_V2" "$SRC_FAST"; do
  [ -f "$f" ] || { echo "missing source file: $f (put it next to this script)"; exit 1; }
done
command -v gcc >/dev/null 2>&1 || { echo "gcc not found"; exit 1; }
if command -v uptime >/dev/null 2>&1; then say "load: $(uptime)"; fi

# ---------- (1) record specs ----------
say "(1) recording specs -> $SPEC"
if [ "$DRY" -eq 0 ]; then
  {
    echo "# spec for label=${LABEL}, $(date)"
    echo "## uname -a"; uname -a
    echo "## gcc --version"; gcc --version 2>&1 | head -1
    echo "## page size"; getconf PAGESIZE 2>/dev/null || getconf PAGE_SIZE 2>/dev/null
    if [ -r /sys/kernel/mm/transparent_hugepage/enabled ]; then
      echo "## transparent_hugepage"; cat /sys/kernel/mm/transparent_hugepage/enabled
    fi
    if command -v lscpu >/dev/null 2>&1; then echo "## lscpu"; lscpu; fi
    if getconf -a >/dev/null 2>&1; then echo "## getconf cache"; getconf -a 2>/dev/null | grep -i CACHE; fi
    platform_specs
  } > "$SPEC" 2>&1
else
  echo "  (would write uname, gcc, page size, THP, lscpu, getconf, platform extras)"
fi

# ---------- (2) compile ----------
say "(2) compiling with: gcc $CFLAGS"
do_cmd gcc $CFLAGS -o check_v2      "$SRC_V2"   -lm || { echo "compile failed: $SRC_V2"; exit 1; }
do_cmd gcc $CFLAGS -o check_v2_fast "$SRC_FAST" -lm || { echo "compile failed: $SRC_FAST"; exit 1; }

# ---------- (4) check one result file ----------
check_csv() {
  f="$1"
  [ -f "$f" ] || { warn "no result file found"; return; }
  rows=$(grep -vc '^#' "$f")
  opt=$(grep '^# optimized_build:' "$f" | head -1)
  secs=$(grep '^# total_seconds:' "$f" | sed 's/.*: //')
  cpus=$(grep -v '^#' "$f" | tail -n +2 | cut -d, -f10 | sort -u | tr '\n' ' ')
  say "    file:  $f"
  say "    rows:  $rows (expected $EXPECT_ROWS)"
  say "    cpu:   $cpus"
  say "    time:  ${secs:-?} s"
  [ "$rows" = "$EXPECT_ROWS" ] || warn "row count $rows != $EXPECT_ROWS (stopped early?)"
  case "$opt" in *yes*) ;; *) warn "not an optimized build: $opt" ;; esac
  [ -n "$secs" ] || warn "no total_seconds line (run did not finish?)"
  if [ "$EXPECT_CPU" = "1" ]; then
    n=$(echo "$cpus" | wc -w | tr -d ' ')
    [ "$n" = "1" ] || warn "the run used more than one core: $cpus"
  fi
  # L1 sanity: median ns at sizes <= 16 KB, shuffled or not (should be ~1-2 ns)
  l1=$(grep -v '^#' "$f" | tail -n +2 | awk -F, '$1<=16384 {print $8}' | sort -n | awk '{a[NR]=$1} END{if(NR) print a[int((NR+1)/2)]}')
  say "    L1 median ns (<=16 KB): ${l1:-?}"
}

# ---------- (3) run ----------
say "(3) running set ${SET}: $RUNS"
START_ALL=$(date +%s)
DONE_FILES=""
i=0
for r in $RUNS; do
  i=$((i+1))
  bin=$(echo "$r" | cut -d: -f1)
  mode=$(echo "$r" | cut -d: -f2)
  lt=$(echo "$r" | cut -d: -f3)
  args="$mode 0 $LABEL"
  [ "$lt" != "-" ] && args="$args $lt"
  say "--- run $i: $bin $args"
  before=$(ls -t results/*.csv 2>/dev/null | head -1)
  # shellcheck disable=SC2086
  do_cmd $PIN ./$bin $args > /dev/null
  if [ "$DRY" -eq 0 ]; then
    after=$(ls -t results/*.csv 2>/dev/null | head -1)
    if [ -z "$after" ] || [ "$after" = "$before" ]; then
      warn "run $i produced no new result file"
    else
      check_csv "$after"
      DONE_FILES="$DONE_FILES $after"
    fi
    platform_check
  fi
done

# ---------- (5) summary ----------
END_ALL=$(date +%s)
say "(5) summary"
say "    total time: $(( (END_ALL-START_ALL)/60 )) min"
for f in $DONE_FILES; do say "    result: $f"; done
[ "$DRY" -eq 0 ] && say "    spec:   $SPEC" && say "    log:    $LOG"
if [ "$WARNINGS" -eq 0 ]; then
  say "all checks passed"
else
  say "$WARNINGS warning(s) - see the lines marked WARNING above"
fi
[ "$DRY" -eq 0 ] && say "copy results/*.csv, $SPEC and $LOG into the project folder results/${LABEL}/ (do not rename)"
