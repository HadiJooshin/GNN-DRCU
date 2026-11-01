#!/bin/bash
# Phase 6 noise-floor control (random K-net lists, 3 seeds; D5 two-phase and D6 guide map), after the main driver
# has finished, so only one router process runs at a time. Usage: run_phase6_rand.sh <design> [...]
set -u
S=/home/hadi/drcu/nnproj/scripts
LOG=/home/hadi/drcu/nnproj/results/phase6/run.log
until grep -q ALLDONE $LOG; do sleep 120; done
for D in "$@"; do
  R=/home/hadi/drcu/run/nn_p6/$D; I=$R/inputs_rand
  [ -e $I ] || ( cd $S && OMP_NUM_THREADS=4 nice ../.venv/bin/python -W ignore p6_random.py $D ) > $R/inputs_rand.log 2>&1 || { echo "$D rand inputs FAILED" >> $LOG; continue; }
  for s in 1 2 3; do
    [ -e $R/d5_r$s ] || $S/run_p6.sh $D d5_r$s -priorityNetsFile $I/prio_r$s.txt -priorityNetsTwoPhase 1 >> $LOG 2>&1
    [ -e $R/d6_r${s}_guide ] || $S/run_p6.sh $D d6_r${s}_guide -histWarmStartFile $I/map_r${s}_guide.csv >> $LOG 2>&1
  done
  echo "$D RAND DONE $(date -Is)" >> $LOG
done
echo "RANDDONE $(date -Is)" >> $LOG
