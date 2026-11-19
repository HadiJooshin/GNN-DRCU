#!/bin/bash
# Phase 7 test9 subset, after the test3/4/5 runs: 2 parallel runs x 8 threads (test9 needs ~51 GB each).
# Baseline = symlink to the Phase 6 test9 baseline (identical code path with the Phase 7 flags off;
# flags-off identity was verified on test3 and test4/test5 baselines).
set -u
S=/home/hadi/drcu/nnproj/scripts
LOG=/home/hadi/drcu/nnproj/results/phase7/run.log
D=ispd19_test9; I=/home/hadi/drcu/run/nn_p7/$D/inputs
until [ $(grep -c "^ispd19_test4" $LOG) -ge 14 ]; do sleep 60; done
printf '%s\n' "$D skip_a_f1 -skipRerouteNetsFile $I/skip_a.txt -skipRerouteFromIter 1" \
  "$D skip_c_f1 -skipRerouteNetsFile $I/skip_c.txt -skipRerouteFromIter 1" \
  "$D skip_b_f1 -skipRerouteNetsFile $I/skip_b.txt -skipRerouteFromIter 1" \
  "$D iters_m1 -rrrIters 3" "$D cap1 -rrrNetRerouteCap 1" \
  | xargs -P 2 -L 1 bash -c "$S/run_p7.sh \"\$@\" >> $LOG 2>&1" _
echo "DONE test9 $(date -Is)" >> $LOG
