#!/bin/bash
# Phase 8 test9 confirmation after Phase 8b: oracle first, model first, oracle last. 2 parallel x 8 threads
# (~51 GB each). Baseline = symlink to the Phase 6 test9 baseline (flags-off identity verified on test3/test5).
set -u
S=/home/hadi/drcu/nnproj/scripts
LOG=/home/hadi/drcu/nnproj/results/phase8/run.log
D=ispd19_test9; I=/home/hadi/drcu/run/nn_p8/$D/inputs
until grep -q "^DONE8b" $LOG; do sleep 60; done
printf '%s\n' "$D prio_oracle_static -rrrPriorityNetsFile $I/oracle_static.txt" \
  "$D prio_model -rrrPriorityNetsFile $I/model.txt" \
  "$D last_oracle_static -rrrPriorityNetsFile $I/oracle_static.txt -rrrPriorityLast 1" \
  | xargs -P 2 -L 1 bash -c "$S/run_p8b.sh \"\$@\" >> $LOG 2>&1" _
echo "DONE test9 $(date -Is)" >> $LOG
