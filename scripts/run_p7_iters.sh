#!/bin/bash
# Phase 7 pilot: value of each RRR round (existing option -rrrIterLimit), 3 parallel runs x 8 threads.
cd /home/hadi/drcu/nnproj/scripts
LOG=/home/hadi/drcu/nnproj/results/phase6/run.log
printf '%s\n' "ispd19_test5 iters1 -rrrIterLimit 1" "ispd19_test5 iters2 -rrrIterLimit 2" "ispd19_test5 iters3 -rrrIterLimit 3" \
  "ispd19_test3 iters1 -rrrIterLimit 1" "ispd19_test3 iters2 -rrrIterLimit 2" "ispd19_test3 iters3 -rrrIterLimit 3" \
  "ispd19_test4 iters2 -rrrIterLimit 2" "ispd19_test4 iters3 -rrrIterLimit 3" "ispd19_test4 iters1 -rrrIterLimit 1" \
  | xargs -P 3 -L 1 bash -c './run_p6.sh "$@" >> '$LOG' 2>&1' _
echo "P7 ITERS DONE $(date -Is)" >> $LOG
