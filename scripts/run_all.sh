#!/bin/bash
# Sequential Phase 1 batch, smallest design first; commit+push small artifacts after each run.
P=/home/hadi/drcu/nnproj
cd $P
push() {  # $1 = message
  for i in 1 2 3 4 5; do
    git add results/runs && git commit -qm "$1" && break
    sleep 20
  done
  for i in 1 2 3; do git push -q origin main && break; sleep 60; done
}
for D in ispd18_test1 ispd19_test1 ispd19_test3 ispd18_test3 ispd18_test2 ispd18_test5 ispd18_test4 ispd19_test2 \
         ispd18_test6 ispd19_test4 ispd18_test9 ispd18_test7 ispd18_test8 ispd19_test6 ispd18_test10 \
         ispd19_test7 ispd19_test8 PINS9 ispd19_test10; do
  if [ $D = PINS9 ]; then
    OUTDIR=/home/hadi/drcu/run/nn_v1/ispd19_test9_pinsonly scripts/run_design.sh ispd19_test9 -exitAfterDumpNetPins true
    RC=$?; D=ispd19_test9_pinsonly
  else
    scripts/run_design.sh $D; RC=$?
  fi
  push "Run $D (exit $RC)"
done
echo ALL DONE
