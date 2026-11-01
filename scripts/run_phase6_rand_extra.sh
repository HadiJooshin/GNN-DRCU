#!/bin/bash
# Phase 6: random-net noise-floor controls for extra designs, in the slot left free by run_phase6_par.sh
# (same slot locks, so the 24-thread cap holds). Usage: run_phase6_rand_extra.sh <design> [...]
set -u
S=/home/hadi/drcu/nnproj/scripts
LOG=/home/hadi/drcu/nnproj/results/phase6/run.log
LK=/home/hadi/drcu/run/nn_p6/.slots
slot() {
  [ -e /home/hadi/drcu/run/nn_p6/$1/$2 ] && return 0
  while :; do
    for i in 1 2 3; do
      exec {fd}>$LK/slot$i
      if flock -n $fd; then
        $S/run_p6.sh "$@" >> $LOG 2>&1; rc=$?
        flock -u $fd; exec {fd}>&-
        return $rc
      fi
      exec {fd}>&-
    done
    sleep 15
  done
}
for D in "$@"; do
  R=/home/hadi/drcu/run/nn_p6/$D; I=$R/inputs_rand
  [ -e $I ] || ( cd $S && OMP_NUM_THREADS=4 nice ../.venv/bin/python -W ignore p6_random.py $D ) > $R/inputs_rand.log 2>&1 || { echo "$D rand inputs FAILED" >> $LOG; continue; }
  for s in 1 2 3; do
    slot $D d5_r$s -priorityNetsFile $I/prio_r$s.txt -priorityNetsTwoPhase 1
    slot $D d6_r${s}_guide -histWarmStartFile $I/map_r${s}_guide.csv
  done
  echo "$D RAND DONE $(date -Is)" >> $LOG
done
