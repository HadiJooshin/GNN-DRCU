#!/bin/bash
# Phase 7 driver: skip-reroute experiments. 3 parallel runs x 8 threads = 24 threads.
# Usage: run_phase7.sh <design> [...]   (runs that already exist are skipped by run_p7.sh refusing)
set -u
S=/home/hadi/drcu/nnproj/scripts
LOG=/home/hadi/drcu/nnproj/results/phase7/run.log
specs() {
  for D in "$@"; do
    I=/home/hadi/drcu/run/nn_p7/$D/inputs
    echo "$D baseline"
    echo "$D cap1 -rrrNetRerouteCap 1"
    echo "$D cap2 -rrrNetRerouteCap 2"
    echo "$D iters_m1 -rrrIters 3"
    for L in a b c r1 r2 r3; do echo "$D skip_${L}_f1 -skipRerouteNetsFile $I/skip_$L.txt -skipRerouteFromIter 1"; done
    for L in a b c r1; do echo "$D skip_${L}_f2 -skipRerouteNetsFile $I/skip_$L.txt -skipRerouteFromIter 2"; done
  done
}
specs "$@" | xargs -P 3 -L 1 bash -c "$S/run_p7.sh \"\$@\" >> $LOG 2>&1" _
echo "DONE $* $(date -Is)" >> $LOG
