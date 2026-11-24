#!/bin/bash
# Phase 11 C: official ISPD evaluation (Innovus via DART's run_innovus_eval.sh, 8 CPUs) of every C arm, one at a time,
# after the router driver has finished (driver_c.log "ALL DONE"). Output run/nn_p11_eval/<design>/<arm>/ (existing dirs
# skipped). Baseline scores are the Phase 9 evaluations (run/nn_p9_eval/<design>/baseline, same DEF).
set -u
B=/home/hadi/drcu/DART/benchmarks/ispd R=/home/hadi/drcu/run/nn_p11 E=/home/hadi/drcu/run/nn_p11_eval
L=/home/hadi/drcu/nnproj/results/phase11/driver_c.log
export INNOVUS_HOME=/usr/local/cadence/INNOVUS211 CDS_LIC_FILE=5280@cadenceuic.webstore.illinois.edu
export EVAL_DIR=$B/downloads/ispd19eval INNOVUS_CPUS=8 MIN_AVAIL_GB=40
until grep -q "ALL DONE" $L; do sleep 120; done
for d in ispd18_test5 ispd19_test4 ispd18_test10 ispd19_test7; do
  for a in g2_drv g2_rs1 g2_rs2 g4_drv g4_rs1 g4_rs2 x2_all x2_drv x2_ru1 x2_ru2; do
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
