#!/bin/bash
# Phase 11 part B, relaunch after the 2026-11-23 hang. run_phase11_dump.sh ran ispd19_test9 and ispd19_test10
# concurrently (~48 GB each); both passed run_p11.sh's start-time memory check before either had grown, and the machine
# stalled under memory pressure until a reboot. Now: the four largest designs run strictly one after another (slot A),
# the small ones in slot B (2 x 8 = 16 threads, peak ~61 GB), and a watchdog kills the newest router run of this user
# if MemAvailable drops below 20 GB (the run is recorded and rerun later).
L=/home/hadi/drcu/nnproj/results/phase11/driver_dump.log
slot() { for d in "$@"; do echo "START $d $(date -Is)" >> $L; ./run_p11.sh $d dump -dumpNetVioFile netvio.csv >> $L 2>&1; done; }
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
echo "RELAUNCH $(date -Is) (dump2: one large design at a time + watchdog)" >> $L
watchdog & WD=$!
slot ispd19_test9 ispd19_test10 ispd19_test8 ispd19_test7 &
A=$!
sleep 60; slot ispd18_test9 ispd18_test6 ispd19_test2 ispd18_test4 ispd18_test3 ispd18_test2 ispd19_test5 ispd19_test3 ispd18_test1 ispd19_test1 &
B=$!
wait $A $B; kill $WD; echo "ALL DONE $(date -Is)" >> $L
