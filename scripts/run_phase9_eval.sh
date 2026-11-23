#!/bin/bash
# Phase 9 follow-up, one job at a time (user request): (1) the missing random control on ispd19_test9, then
# (2) the official ISPD contest evaluator (Innovus via DART's run_innovus_eval.sh, 8 CPUs, memory watchdog) on the
# baseline, oracle and random solutions of all 20 designs. Evaluations go to run/nn_p9_eval/<design>/<arm>/
# (old run dirs untouched); existing eval dirs are skipped. Each job waits until no router or Innovus job runs.
set -u
S=/home/hadi/drcu/nnproj/scripts
LOG=/home/hadi/drcu/nnproj/results/phase9/run.log
B=/home/hadi/drcu/DART/benchmarks/ispd R=/home/hadi/drcu/run E=/home/hadi/drcu/run/nn_p9_eval
export INNOVUS_HOME=/usr/local/cadence/INNOVUS211 CDS_LIC_FILE=5280@cadenceuic.webstore.illinois.edu
export EVAL_DIR=$B/downloads/ispd19eval INNOVUS_CPUS=8 MIN_AVAIL_GB=40
idle() { while pgrep -x ispd19dr > /dev/null || pgrep -f "innovus.*-no_gui|bin/innovus" > /dev/null; do sleep 60; done; }

# (1) random control on ispd19_test9
I=$R/nn_p9/ispd19_test9/inputs
[ -e $R/nn_p9/ispd19_test9/d5_rand1 ] || { idle; $S/run_p9.sh ispd19_test9 d5_rand1 -priorityNetsFile $I/rand1.txt -priorityNetsTwoPhase 1 >> $LOG 2>&1; }

# (2) official evaluation
sol() {  # sol <design> <arm> -> routed DEF of that run
  local d=$1 a=$2 p6=0
  case $d in ispd19_test3|ispd19_test4|ispd19_test5|ispd19_test9) p6=1;; esac
  case $a in
    baseline) [ $d = ispd19_test9 ] && echo $R/nn_p6/$d/baseline/$d.solution.def || echo $R/nn_v1/$d/$d.solution.def ;;
    oracle) [ $p6 = 1 ] && echo $R/nn_p6/$d/d5_a/$d.solution.def || echo $R/nn_p9/$d/d5_oracle/$d.solution.def ;;
    random) [ $p6 = 1 ] && [ $d != ispd19_test9 ] && echo $R/nn_p6/$d/d5_r1/$d.solution.def || echo $R/nn_p9/$d/d5_rand1/$d.solution.def ;;
  esac
}
for d in ispd18_test{1..10} ispd19_test1 ispd19_test3 ispd19_test5 ispd19_test2 ispd19_test4 ispd19_test6 \
         ispd19_test7 ispd19_test8 ispd19_test9 ispd19_test10; do
  for a in baseline oracle random; do
    O=$E/$d/$a; [ -e $O ] && continue
    f=$(sol $d $a); [ -s $f ] || { echo "eval $d $a: missing $f" >> $LOG; continue; }
    G=$B/$d/$d.input.guide; [ -e $G ] || G=$B/$d/$d.guide  # same fallback as run_p9.sh (ispd19_test1/2/3/6)
    idle; mkdir -p $O; echo "$f" > $O/solution_path.txt
    st=$(date -Is)
    nice $B/../../scripts/eval/run_innovus_eval.sh $B/$d/$d.input.lef $G $B/$d/$d.input.def $f $O eval > $O/innovus_eval.log 2>&1
    rc=$?; [ -s $O/eval_eval.score.rpt ] || rc="$rc NO_SCORE_REPORT"
    echo "eval $d $a rc=$rc $st -> $(date -Is) $(grep -o 'Total Score | [0-9.]*' $O/innovus_eval.log | tail -1)" >> $LOG
  done
done
echo "EVAL DONE $(date -Is)" >> $LOG
