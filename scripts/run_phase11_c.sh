#!/bin/bash
# Phase 11 C oracle stage (PLAN.md "C, oracle stage"): 10 router arms on each of 4 dev designs, build_p11, + -dumpNetVioFile
# (read-only) for unresolved counts. ispd19_test7 strictly alone in slot A; the three smaller designs in slot B
# (2 x 8 threads + GPU jobs 2 x 3 = 22). Watchdog: kill the newest router run of this user if MemAvailable < 20 GB.
# Innovus evaluations run afterwards, one at a time (run_phase11_c_eval.sh).
cd /home/hadi/drcu/nnproj/scripts
export BIN=/home/hadi/drcu/build_p11/ispd19dr
L=/home/hadi/drcu/nnproj/results/phase11/driver_c.log
arms() {  # arms <design>  -> "variant args" lines
  local I=/home/hadi/drcu/run/nn_p11/$1/inputs_c
  for k in 2 4; do for s in drv rs1 rs2; do echo "g${k}_$s -extraGuideExpandNetsFile $I/$s.txt -extraGuideExpand $k"; done; done
  echo "x2_all -extraRrrIters 2"
  for s in drv ru1 ru2; do echo "x2_$s -extraRrrIters 2 -extraRrrNetsFile $I/$s.txt"; done
}
slot() {
  for d in "$@"; do
    arms $d | while read v args; do
      [ -e /home/hadi/drcu/run/nn_p11/$d/$v ] && continue
      echo "START $d $v $(date -Is)" >> $L
      ./run_p11.sh $d $v -dumpNetVioFile netvio.csv $args >> $L 2>&1 < /dev/null
    done
  done
}
watchdog() {
  while :; do
    A=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo)
    if [ "$A" -lt 20 ]; then
      P=$(pgrep -u hadi -n -f "build_p11/ispd19dr")
      [ -n "$P" ] && { echo "WATCHDOG $(date -Is) MemAvailable=${A}G: killing newest router run pid $P" >> $L; kill $P; sleep 120; }
    fi
    sleep 20
  done
}
echo "LAUNCH $(date -Is)" >> $L
watchdog & WD=$!
slot ispd19_test7 & A=$!
sleep 60; slot ispd18_test5 ispd19_test4 ispd18_test10 & B=$!
wait $A $B; kill $WD; echo "ALL DONE $(date -Is)" >> $L
