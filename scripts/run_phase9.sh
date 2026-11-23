#!/bin/bash
# Phase 9 driver: D5 two-phase (oracle / random K nets routed first in iteration 0) on every ISPD-18/19 design
# not already covered by Phase 6. A router start waits until fewer than 3 ispd19dr processes run (3 x 8 = 24
# threads in total, including other jobs), and only one start is evaluated at a time (flock).
set -u
S=/home/hadi/drcu/nnproj/scripts
LOG=/home/hadi/drcu/nnproj/results/phase9/run.log
LK=/home/hadi/drcu/run/nn_p9/.gate
gated() {  # gated <design> <variant> [args]
  [ -e /home/hadi/drcu/run/nn_p9/$1/$2 ] && return 0
  exec 9>$LK
  flock 9
  while [ $(pgrep -c -x ispd19dr) -ge 3 ]; do sleep 30; done
  $S/run_p9.sh "$@" >> $LOG 2>&1 &
  pid=$!
  sleep 60   # let the router appear in the process list before the next start is evaluated
  flock -u 9; exec 9>&-
  wait $pid
}
export -f gated; export S LOG LK
for D in ispd19_test10 ispd19_test8 ispd19_test7 ispd19_test6 ispd19_test2 ispd18_test10 ispd18_test7 ispd18_test8 \
         ispd18_test9 ispd18_test4 ispd18_test6 ispd18_test5 ispd18_test2 ispd18_test3 ispd19_test1 ispd18_test1; do
  I=/home/hadi/drcu/run/nn_p9/$D/inputs
  echo "$D d5_oracle -priorityNetsFile $I/oracle.txt -priorityNetsTwoPhase 1"
  echo "$D d5_rand1 -priorityNetsFile $I/rand1.txt -priorityNetsTwoPhase 1"
done | xargs -P 3 -L 1 bash -c 'gated "$@"' _
echo "DONE $(date -Is)" >> $LOG
