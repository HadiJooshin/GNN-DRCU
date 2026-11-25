#!/bin/bash
# Phase 11 D (PLAN.md section D): x2_all and x2_frz on all 20 designs (build_p11d), then Innovus one at a time.
# Slot A: ispd19_test7-10 strictly one after another. Slots B and C: the other designs (3 x 8 = 24 threads in total).
# Watchdog: kill the newest router run of this user if MemAvailable < 20 GB. Existing run dirs are skipped (failed runs
# are renamed *_FAILED_* before a rerun).
cd /home/hadi/drcu/nnproj/scripts
export BIN=/home/hadi/drcu/build_p11d/ispd19dr
L=/home/hadi/drcu/nnproj/results/phase11/driver_d.log
run() {  # run <design> <arm>
  local d=$1 a=$2; [ -e /home/hadi/drcu/run/nn_p11/$d/$a ] && return
  local x="-extraRrrIters 2"; [ $a = x2_frz ] && x="$x -extraRrrFreeze 1"
  echo "START $d $a $(date -Is)" >> $L
  ./run_p11.sh $d $a -dumpNetVioFile netvio.csv $x >> $L 2>&1 < /dev/null
}
slot() { for d in "$@"; do run $d x2_frz; run $d x2_all; done; }
watchdog() {
  while :; do
    A=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo)
    if [ "$A" -lt 20 ]; then
      P=$(pgrep -u hadi -n -f "build_p11d/ispd19dr")
      [ -n "$P" ] && { echo "WATCHDOG $(date -Is) MemAvailable=${A}G: killing newest router run pid $P" >> $L; kill $P; sleep 120; }
    fi
    sleep 20
  done
}
echo "LAUNCH $(date -Is)" >> $L
watchdog & WD=$!
slot ispd19_test7 ispd19_test8 ispd19_test9 ispd19_test10 & A=$!
sleep 60; slot ispd19_test6 ispd18_test10 ispd18_test8 ispd18_test6 ispd18_test3 ispd19_test5 ispd18_test2 ispd19_test1 & B=$!
sleep 60; slot ispd19_test4 ispd19_test2 ispd18_test7 ispd18_test9 ispd18_test4 ispd18_test5 ispd19_test3 ispd18_test1 & C=$!
wait $A $B $C; kill $WD; echo "ALL DONE $(date -Is)" >> $L
# Innovus evaluations, one at a time
B=/home/hadi/drcu/DART/benchmarks/ispd R=/home/hadi/drcu/run/nn_p11 E=/home/hadi/drcu/run/nn_p11_eval
export INNOVUS_HOME=/usr/local/cadence/INNOVUS211 CDS_LIC_FILE=5280@cadenceuic.webstore.illinois.edu
export EVAL_DIR=$B/downloads/ispd19eval INNOVUS_CPUS=8 MIN_AVAIL_GB=40
for d in ispd18_test{1..10} ispd19_test{1..10}; do
  for a in x2_all x2_frz; do
    O=$E/$d/$a; [ -e $O ] && continue
    f=$R/$d/$a/$d.solution.def; [ -s $f ] || { echo "eval $d $a: missing $f" >> $L; continue; }
    G=$B/$d/$d.input.guide; [ -e $G ] || G=$B/$d/$d.guide
    mkdir -p $O; echo "$f" > $O/solution_path.txt; st=$(date -Is)
    nice $B/../../scripts/eval/run_innovus_eval.sh $B/$d/$d.input.lef $G $B/$d/$d.input.def $f $O eval > $O/innovus_eval.log 2>&1
    rc=$?; [ -s $O/eval_eval.score.rpt ] || rc="$rc NO_SCORE_REPORT"
    echo "eval $d $a rc=$rc $st -> $(date -Is) $(grep -o 'Total Score | [0-9.]*' $O/innovus_eval.log | tail -1)" >> $L
  done
done
echo "EVAL DONE $(date -Is)" >> $L
