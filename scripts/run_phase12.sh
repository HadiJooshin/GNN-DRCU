#!/bin/bash
# Phase 12 (results/phase12/PLAN.md): model-LAST validation, 4 arms x 20 designs, build_p8b.
# Slot A: ispd19_test7-10 strictly one after another. Slot B: the other 16 designs. Innovus loop: one evaluation at a
# time, as solutions appear (2 x 8 router threads + 8 Innovus = 24 threads).
# Watchdog: kill the newest Phase 12 router run if MemAvailable < 20 GB. Disk gate: wait while /home < 100 GB free.
# Existing run dirs are skipped (failed runs are renamed *_FAILED_<reason> before a rerun).
cd /home/hadi/drcu/nnproj/scripts
L=/home/hadi/drcu/nnproj/results/phase12/driver.log
R=/home/hadi/drcu/run/nn_p12 E=/home/hadi/drcu/run/nn_p12_eval
ARMS="last_model last_size last_rand1 last_rand2"
disk() { while [ $(df --output=avail -BG /home | tail -1 | tr -dc 0-9) -lt 100 ]; do echo "$(date -Is) waiting for disk" >> $L; sleep 600; done; }
run() {  # run <design> <arm>
  local d=$1 a=$2 I=$R/$1/inputs x
  [ -e $R/$d/$a ] && return
  local F=$(python3 -c "import json;print(json.load(open('$I/summary.json'))['f_model'])")
  case $a in
    last_model) x="-rrrPriorityNetsFile $I/model.txt" ;;
    last_size)  x="-rrrPriorityNetsFile $I/size.txt" ;;
    last_rand1) x="-rrrPriorityRandomFrac $F -rrrPriorityRandomSeed 1" ;;
    last_rand2) x="-rrrPriorityRandomFrac $F -rrrPriorityRandomSeed 2" ;;
  esac
  disk; echo "START $d $a $(date -Is)" >> $L
  ./run_p12.sh $d $a $x -rrrPriorityLast 1 >> $L 2>&1 < /dev/null
}
slot() { for d in "$@"; do for a in $ARMS; do run $d $a; done; done; echo "SLOT DONE $* $(date -Is)" >> $L; }
watchdog() {
  while :; do
    A=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo)
    if [ "$A" -lt 20 ]; then
      P=$(pgrep -u hadi -n -f "build_p8b/ispd19dr.*nn_p12")
      [ -n "$P" ] && { echo "WATCHDOG $(date -Is) MemAvailable=${A}G: killing newest router run pid $P" >> $L; kill $P; sleep 120; }
    fi
    sleep 20
  done
}
evalloop() {  # one Innovus at a time; a run is ready once run_p12.sh logged it in the manifest with rc=0
  B=/home/hadi/drcu/DART/benchmarks/ispd M=/home/hadi/drcu/nnproj/results/phase12/manifest.tsv
  export INNOVUS_HOME=/usr/local/cadence/INNOVUS211 CDS_LIC_FILE=5280@cadenceuic.webstore.illinois.edu
  export EVAL_DIR=$B/downloads/ispd19eval INNOVUS_CPUS=8 MIN_AVAIL_GB=40
  while :; do
    todo=0; did=0; done_routing=0; grep -q "^ROUTER DONE" $L && done_routing=1
    for d in ispd18_test{1..10} ispd19_test{1..10}; do
      for a in $ARMS; do
        O=$E/$d/$a; [ -e $O ] && continue
        todo=1; f=$R/$d/$a/$d.solution.def
        awk -F'\t' -v d=$d -v a=$a '$1==d && $2==a && $5==0 {ok=1} END {exit !ok}' $M 2>/dev/null && [ -s $f ] || continue
        G=$B/$d/$d.input.guide; [ -e $G ] || G=$B/$d/$d.guide
        mkdir -p $O; echo "$f" > $O/solution_path.txt; st=$(date -Is)
        nice $B/../../scripts/eval/run_innovus_eval.sh $B/$d/$d.input.lef $G $B/$d/$d.input.def $f $O eval > $O/innovus_eval.log 2>&1
        rc=$?; [ -s $O/eval_eval.score.rpt ] || rc="$rc NO_SCORE_REPORT"
        echo "eval $d $a rc=$rc $st -> $(date -Is) $(grep -o 'Total Score | [0-9.]*' $O/innovus_eval.log | tail -1)" >> $L
        did=1
      done
    done
    [ $todo = 0 ] && break
    [ $done_routing = 1 ] && [ $did = 0 ] && { echo "eval: runs without a usable solution remain" >> $L; break; }
    sleep 120
  done
  echo "EVAL DONE $(date -Is)" >> $L
}
echo "LAUNCH $(date -Is)" >> $L
watchdog & WD=$!
evalloop & EV=$!
slot ispd19_test7 ispd19_test8 ispd19_test9 ispd19_test10 & A=$!
sleep 60
slot ispd19_test6 ispd18_test10 ispd19_test4 ispd19_test2 ispd18_test8 ispd18_test7 ispd18_test9 ispd18_test6 \
     ispd18_test4 ispd18_test5 ispd18_test3 ispd18_test2 ispd19_test5 ispd19_test1 ispd19_test3 ispd18_test1 & B=$!
wait $A $B; kill $WD; echo "ROUTER DONE $(date -Is)" >> $L
wait $EV
