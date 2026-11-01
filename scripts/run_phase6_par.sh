#!/bin/bash
# Phase 6 parallel driver: 3 slots x 8 threads = 24 threads in total (flock on slot files), at most 2 concurrent
# test9 runs (lane A uses 2 workers). Runs that already exist are skipped. Replaces run_phase6.sh / _rand.sh.
set -u
S=/home/hadi/drcu/nnproj/scripts
LOG=/home/hadi/drcu/nnproj/results/phase6/run.log
LK=/home/hadi/drcu/run/nn_p6/.slots; mkdir -p $LK

slot() {  # slot <design> <variant> [args]: run_p6.sh while holding one of 3 slot locks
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
export -f slot; export S LOG LK

inputs() {  # inputs <design> <script> <dir>
  R=/home/hadi/drcu/run/nn_p6/$1
  [ -e $R/$3 ] || ( cd $S && OMP_NUM_THREADS=4 nice ../.venv/bin/python -W ignore $2 $1 ) > $R/$3.log 2>&1
}

main_runs() {  # one line per run: <design> <variant> <args...>
  D=$1; R=/home/hadi/drcu/run/nn_p6/$D; I=$R/inputs
  for P in a b c; do echo "$D d5_$P -priorityNetsFile $I/prio_$P.txt -priorityNetsTwoPhase 1"; done
  echo "$D d6_a_oracle -histWarmStartFile $R/baseline/hist_final.csv"
  for P in a b c; do for M in guide guide_r2; do echo "$D d6_${P}_$M -histWarmStartFile $I/map_${P}_$M.csv"; done; done
}
rand_runs() {
  D=$1; I=/home/hadi/drcu/run/nn_p6/$D/inputs_rand
  for s in 1 2 3; do
    echo "$D d5_r$s -priorityNetsFile $I/prio_r$s.txt -priorityNetsTwoPhase 1"
    echo "$D d6_r${s}_guide -histWarmStartFile $I/map_r${s}_guide.csv"
  done
}
base() { R=/home/hadi/drcu/run/nn_p6/$1; slot $1 baseline -dumpGuideGridFile $R/baseline/guidegrid.csv -dumpHistCostFile $R/baseline/hist_final.csv; }

lane() {  # lane <design> <workers>: baseline, inputs, then the 10 runs with <workers> parallel workers
  base $1 && inputs $1 p6_inputs.py inputs && main_runs $1 | xargs -P $2 -L 1 bash -c 'slot "$@"' _
  echo "$1 DONE $(date -Is)" >> $LOG
}

lane ispd19_test9 2 &
lane ispd19_test4 2 &
( main_runs ispd19_test3 | xargs -P 1 -L 1 bash -c 'slot "$@"' _
  for D in ispd19_test5 ispd19_test3; do inputs $D p6_random.py inputs_rand && rand_runs $D | xargs -P 1 -L 1 bash -c 'slot "$@"' _; echo "$D RAND DONE $(date -Is)" >> $LOG; done ) &
wait
echo "ALLDONE $(date -Is)" >> $LOG
