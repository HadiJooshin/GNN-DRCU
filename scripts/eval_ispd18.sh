#!/bin/bash
# Innovus DRC (DART's ISPD'19 evaluator wrapper) on the nn_v1 ISPD-18 solutions, 2 at a time x 8 CPUs.
export INNOVUS_HOME=/usr/local/cadence/INNOVUS211 CDS_LIC_FILE=5280@cadenceuic.webstore.illinois.edu
export EVAL_DIR=/home/hadi/drcu/DART/benchmarks/ispd/downloads/ispd19eval INNOVUS_CPUS=8 MIN_AVAIL_GB=40
B=/home/hadi/drcu/DART/benchmarks/ispd R=/home/hadi/drcu/run/nn_v1
one() {
  local d=$1; [ -e $R/$d/innovus ] && { echo "skip $d"; return; }
  nice /home/hadi/drcu/DART/scripts/eval/run_innovus_eval.sh $B/$d/$d.input.lef $B/$d/$d.input.guide $B/$d/$d.input.def \
    $R/$d/$d.solution.def $R/$d/innovus eval > $R/$d/innovus_eval.log 2>&1
  echo "$d rc=$? $(date -Is)"
}
export -f one; export B R
printf "%s\n" ispd18_test1 ispd18_test2 ispd18_test3 ispd18_test4 ispd18_test5 ispd18_test6 ispd18_test7 ispd18_test8 ispd18_test9 ispd18_test10 | xargs -P2 -I{} bash -c 'one {}'
echo EVAL DONE
