#!/bin/bash
# Phase 9, one router run at a time (user request after low RAM): waits until no ispd19dr process runs, then
# runs the remaining D5 oracle / random runs smallest design first (ispd19_test10 last), then the Phase 8 test9
# checks. run_p9.sh / run_p8b.sh also wait for enough free memory before each run. Existing run dirs are skipped.
set -u
S=/home/hadi/drcu/nnproj/scripts
LOG=/home/hadi/drcu/nnproj/results/phase9/run.log
idle() { while pgrep -x ispd19dr > /dev/null; do sleep 60; done; }
for D in ispd18_test1 ispd19_test1 ispd18_test2 ispd18_test3 ispd18_test5 ispd18_test6 ispd18_test4 ispd18_test9 \
         ispd18_test8 ispd18_test7 ispd19_test2 ispd18_test10 ispd19_test6 ispd19_test7 ispd19_test8 ispd19_test10; do
  I=/home/hadi/drcu/run/nn_p9/$D/inputs
  for V in oracle rand1; do
    [ -e /home/hadi/drcu/run/nn_p9/$D/d5_$V ] && continue
    idle; $S/run_p9.sh $D d5_$V -priorityNetsFile $I/$V.txt -priorityNetsTwoPhase 1 >> $LOG 2>&1
  done
done
echo "DONE $(date -Is)" >> $LOG
D=ispd19_test9; I=/home/hadi/drcu/run/nn_p8/$D/inputs; L8=/home/hadi/drcu/nnproj/results/phase8/run.log
for spec in "prio_oracle_static -rrrPriorityNetsFile $I/oracle_static.txt" "prio_model -rrrPriorityNetsFile $I/model.txt" \
            "last_oracle_static -rrrPriorityNetsFile $I/oracle_static.txt -rrrPriorityLast 1"; do
  set -- $spec
  [ -e /home/hadi/drcu/run/nn_p8/$D/$1 ] && continue
  idle; $S/run_p8b.sh $D $spec >> $L8 2>&1
done
echo "DONE test9 $(date -Is)" >> $L8
