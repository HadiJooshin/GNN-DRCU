#!/bin/bash
# Phase 11 conflict-graph dump runs (build_p11c: -dumpVioEdgesFile, read-only; also -dumpNetVioFile for a consistency check).
# Same safety scheme as run_phase11_dump2.sh: the four largest designs strictly one after another (slot A), the rest in
# slot B (2 x 8 threads; with the GPU jobs' 2 x 3 threads = 22), watchdog kills the newest router run of this user if
# MemAvailable < 20 GB. ispd18_test5 was the bit-identity test run (done).
cd /home/hadi/drcu/nnproj/scripts
export BIN=/home/hadi/drcu/build_p11c/ispd19dr
L=/home/hadi/drcu/nnproj/results/phase11/driver_conflict.log
slot() { for d in "$@"; do echo "START $d $(date -Is)" >> $L; ./run_p11.sh $d conflict -dumpNetVioFile netvio.csv -dumpVioEdgesFile vioedges.csv >> $L 2>&1; done; }
watchdog() {
  while :; do
    A=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo)
    if [ "$A" -lt 20 ]; then
      P=$(pgrep -u hadi -n -f "build_p11c/ispd19dr")
      [ -n "$P" ] && { echo "WATCHDOG $(date -Is) MemAvailable=${A}G: killing newest router run pid $P" >> $L; kill $P; sleep 120; }
    fi
    sleep 20
  done
}
echo "LAUNCH $(date -Is)" >> $L
watchdog & WD=$!
slot ispd19_test9 ispd19_test10 ispd19_test8 ispd19_test7 &
A=$!
sleep 60; slot ispd19_test6 ispd19_test4 ispd19_test2 ispd18_test10 ispd18_test8 ispd18_test7 ispd18_test9 ispd18_test6 ispd18_test4 ispd18_test3 ispd18_test2 ispd19_test5 ispd19_test3 ispd18_test1 ispd19_test1 &
B=$!
wait $A $B; kill $WD; echo "ALL DONE $(date -Is)" >> $L
