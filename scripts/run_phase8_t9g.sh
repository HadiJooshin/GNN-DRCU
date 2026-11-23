#!/bin/bash
# Phase 8 test9 confirmation (oracle first, model first, oracle last), started through the Phase 9 gate
# (fewer than 3 ispd19dr processes, i.e. at most 24 threads in total). Replaces run_phase8_t9.sh.
set -u
S=/home/hadi/drcu/nnproj/scripts
LOG=/home/hadi/drcu/nnproj/results/phase8/run.log
LK=/home/hadi/drcu/run/nn_p9/.gate
D=ispd19_test9; I=/home/hadi/drcu/run/nn_p8/$D/inputs
until grep -q "^DONE8b" $LOG; do sleep 60; done
gated() {
  [ -e /home/hadi/drcu/run/nn_p8/$1/$2 ] && return 0
  exec 9>$LK; flock 9
  while [ $(pgrep -c -x ispd19dr) -ge 3 ]; do sleep 30; done
  $S/run_p8b.sh "$@" >> $LOG 2>&1 &
  pid=$!; sleep 60; flock -u 9; exec 9>&-
  wait $pid
}
export -f gated; export S LOG LK
printf '%s\n' "$D prio_oracle_static -rrrPriorityNetsFile $I/oracle_static.txt" \
  "$D prio_model -rrrPriorityNetsFile $I/model.txt" \
  "$D last_oracle_static -rrrPriorityNetsFile $I/oracle_static.txt -rrrPriorityLast 1" \
  | xargs -P 2 -L 1 bash -c 'gated "$@"' _
echo "DONE test9 $(date -Is)" >> $LOG
