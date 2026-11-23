#!/bin/bash
# Phase 8b: direction check (critical nets routed LAST in RRR rounds) and the fixable-late oracle, after the
# Phase 8 runs on the same designs. 3 parallel runs x 8 threads. Usage: run_phase8b.sh <design> [...]
set -u
S=/home/hadi/drcu/nnproj/scripts
LOG=/home/hadi/drcu/nnproj/results/phase8/run.log
until grep -q "^DONE ispd19_test3 ispd19_test5 ispd19_test4" $LOG; do sleep 60; done
specs() {
  echo "ispd19_test3 baseline_p8b"
  for D in "$@"; do
    I=/home/hadi/drcu/run/nn_p8/$D/inputs; J=/home/hadi/drcu/run/nn_p8/$D/inputs_b
    F=$(python3 -c "import json;print(json.load(open('$I/summary.json'))['f_model'])")
    echo "$D last_oracle_static -rrrPriorityNetsFile $I/oracle_static.txt -rrrPriorityLast 1"
    echo "$D last_model -rrrPriorityNetsFile $I/model.txt -rrrPriorityLast 1"
    echo "$D last_rand1 -rrrPriorityRandomFrac $F -rrrPriorityRandomSeed 1 -rrrPriorityLast 1"
    echo "$D prio_oracle_fixable -rrrPriorityNetsFile $J/oracle_fixable.txt"
    echo "$D last_oracle_fixable -rrrPriorityNetsFile $J/oracle_fixable.txt -rrrPriorityLast 1"
  done
}
specs "$@" | xargs -P 3 -L 1 bash -c "$S/run_p8b.sh \"\$@\" >> $LOG 2>&1" _
echo "DONE8b $* $(date -Is)" >> $LOG
