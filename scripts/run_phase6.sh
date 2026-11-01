#!/bin/bash
# Phase 6 driver: for each design, sequentially: baseline (+ guide-grid and final hist dumps), inputs, then the
# D5 (two-phase priority) and D6 (hist warm-start) runs. One router process at a time. Skips finished runs.
# Usage: run_phase6.sh <design> [<design> ...]
set -u
S=/home/hadi/drcu/nnproj/scripts
LOG=/home/hadi/drcu/nnproj/results/phase6/run.log
for D in "$@"; do
  R=/home/hadi/drcu/run/nn_p6/$D
  if [ ! -e $R/baseline ]; then
    $S/run_p6.sh $D baseline -dumpGuideGridFile $R/baseline/guidegrid.csv -dumpHistCostFile $R/baseline/hist_final.csv >> $LOG 2>&1 || { echo "$D baseline FAILED" >> $LOG; continue; }
  fi
  if [ ! -e $R/inputs ]; then
    ( cd $S && OMP_NUM_THREADS=4 nice ../.venv/bin/python -W ignore p6_inputs.py $D ) > $R/inputs.log 2>&1 || { echo "$D inputs FAILED" >> $LOG; continue; }
  fi
  I=$R/inputs
  for P in a b c; do
    [ -e $R/d5_$P ] || $S/run_p6.sh $D d5_$P -priorityNetsFile $I/prio_$P.txt -priorityNetsTwoPhase 1 >> $LOG 2>&1
  done
  [ -e $R/d6_a_oracle ] || $S/run_p6.sh $D d6_a_oracle -histWarmStartFile $R/baseline/hist_final.csv >> $LOG 2>&1
  for P in a b c; do
    for M in guide guide_r2; do
      [ -e $R/d6_${P}_$M ] || $S/run_p6.sh $D d6_${P}_$M -histWarmStartFile $I/map_${P}_$M.csv >> $LOG 2>&1
    done
  done
  echo "$D DONE $(date -Is)" >> $LOG
done
echo "ALLDONE $(date -Is)" >> $LOG
