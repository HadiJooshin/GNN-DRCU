#!/bin/bash
# Phase 11 part B: one instrumented baseline run per design (-dumpNetVioFile; routed output identical to the baseline,
# verified on ispd18_test5). 3 slots x 8 threads = 24 threads: two slots run the four largest designs one after another,
# the third runs the rest. run_p11.sh waits for enough free memory before each start.
L=/home/hadi/drcu/nnproj/results/phase11/driver_dump.log
slot() { for d in "$@"; do echo "START $d $(date -Is)" >> $L; ./run_p11.sh $d dump -dumpNetVioFile netvio.csv >> $L 2>&1; done; }
slot ispd19_test9 ispd19_test7 &
sleep 120; slot ispd19_test10 ispd19_test8 &
sleep 120; slot ispd19_test6 ispd18_test10 ispd19_test4 ispd18_test7 ispd18_test8 ispd18_test9 ispd18_test6 ispd19_test2 \
  ispd18_test4 ispd18_test3 ispd18_test2 ispd19_test5 ispd19_test3 ispd18_test1 ispd19_test1 &
wait; echo "ALL DONE $(date -Is)" >> $L
