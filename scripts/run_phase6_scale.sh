#!/bin/bash
# Phase 6 optional check (test3 only): D6 guide map from the true labels at 0.1x and 0.01x strength
# (usage column scaled from inputs/map_a_guide.csv). Uses the shared slot locks (24-thread cap).
set -u
S=/home/hadi/drcu/nnproj/scripts
LOG=/home/hadi/drcu/nnproj/results/phase6/run.log
LK=/home/hadi/drcu/run/nn_p6/.slots
D=ispd19_test3; I=/home/hadi/drcu/run/nn_p6/$D/inputs_scale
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
for f in 0.1 0.01; do slot $D d6_a_guide_x$f -histWarmStartFile $I/map_a_guide_x$f.csv; done
echo "$D SCALE DONE $(date -Is)" >> $LOG
