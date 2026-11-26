#!/bin/bash
# Phase 11 D reruns after the 2026-11-25 ~18:12 disk-full window (failed dirs kept as *_FAILED_diskfull).
# Small designs now in 2 slots (2 x 8 threads, next to slot A's ispd19_test10 run); ispd19_test8 only after the main
# driver's router runs are done (large designs one at a time); then Innovus for anything not yet evaluated.
# Each start waits while /home has < 100 GB free.
cd /home/hadi/drcu/nnproj/scripts
export BIN=/home/hadi/drcu/build_p11d/ispd19dr
L=/home/hadi/drcu/nnproj/results/phase11/driver_d.log
disk() { while [ $(df --output=avail -BG /home | tail -1 | tr -dc 0-9) -lt 100 ]; do echo "$(date -Is) waiting for disk" >> $L; sleep 600; done; }
run() {
  local d=$1 a=$2; [ -e /home/hadi/drcu/run/nn_p11/$d/$a ] && return
  local x="-extraRrrIters 2"; [ $a = x2_frz ] && x="$x -extraRrrFreeze 1"
  disk; echo "START(rerun) $d $a $(date -Is)" >> $L
  ./run_p11.sh $d $a -dumpNetVioFile netvio.csv $x >> $L 2>&1 < /dev/null
}
slot() { for d in "$@"; do run $d x2_frz; run $d x2_all; done; }
echo "RERUN LAUNCH $(date -Is)" >> $L
slot ispd18_test9 ispd18_test4 ispd19_test3 & P1=$!
sleep 60; slot ispd18_test10 ispd18_test8 ispd18_test1 & P2=$!
wait $P1 $P2
until grep -q "^ALL DONE" $L; do sleep 120; done
slot ispd19_test8
echo "RERUN ROUTER DONE $(date -Is)" >> $L
until grep -q "^EVAL DONE" $L; do sleep 120; done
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
echo "RERUN EVAL DONE $(date -Is)" >> $L
