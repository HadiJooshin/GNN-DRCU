#!/bin/bash
# Phase 8 driver: critical nets first within RRR rounds. 3 parallel runs x 8 threads = 24 threads.
# Usage: run_phase8.sh <design> [...]; f (online / random set size) is read from inputs/summary.json (f_model).
set -u
S=/home/hadi/drcu/nnproj/scripts
LOG=/home/hadi/drcu/nnproj/results/phase8/run.log
specs() {
  for D in "$@"; do
    I=/home/hadi/drcu/run/nn_p8/$D/inputs
    F=$(python3 -c "import json;print(json.load(open('$I/summary.json'))['f_model'])")
    echo "$D baseline"
    for L in oracle_static oracle_round model size; do echo "$D prio_$L -rrrPriorityNetsFile $I/$L.txt"; done
    echo "$D prio_viocost -rrrPriorityByVioCost $F"
    echo "$D prio_history -rrrPriorityByHistory 1"
    for s in 1 2 3; do echo "$D prio_rand$s -rrrPriorityRandomFrac $F -rrrPriorityRandomSeed $s"; done
  done
}
specs "$@" | xargs -P 3 -L 1 bash -c "$S/run_p8.sh \"\$@\" >> $LOG 2>&1" _
echo "DONE $* $(date -Is)" >> $LOG
