#!/bin/bash
# Phase 9: one Dr. CU run (route the true critical nets first, all benchmarks), niced.
# Usage: run_p6.sh <design> <variant> [extra router args...]
# Binary: /home/hadi/drcu/build_p8/ispd19dr (D5 two-phase unchanged since the dataset binary; flags-off identity checked on test3/4/5).
# Output: /home/hadi/drcu/run/nn_p9/<design>/<variant>/ (refuses if the dir exists).
# Every run gets -reportFinalUnresolvedNets 1 (read-only, after the RRR loop).
# Small artifacts (log, cmdline, timing, gzipped census) are copied to nnproj/results/phase9/runs/<design>/<variant>/.
set -u
D=$1; V=$2; shift 2
BIN=/home/hadi/drcu/build_p8/ispd19dr
B=/home/hadi/drcu/DART/benchmarks/ispd/$D
OUT=/home/hadi/drcu/run/nn_p9/$D/$V
G=$B/$D.input.guide; [ -e $G ] || G=$B/$D.guide
P=/home/hadi/drcu/nnproj
[ -e "$OUT" ] && { echo "refusing: $OUT exists"; exit 2; }
NETS=$(grep -m1 -E "^NETS [0-9]+" $B/$D.input.def | awk '{print $2}')
NEED=$(( NETS * 60 / 1000000 + 15 ))
while :; do
  AVAIL=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo)
  [ "$AVAIL" -ge "$NEED" ] && break
  echo "$(date +%T) waiting for memory: avail=${AVAIL}G need=${NEED}G"; sleep 300
done
mkdir -p $OUT
CMD="$BIN -lef $B/$D.input.lef -def $B/$D.input.def -guide $G -threads 8 -tat 2000000000 -output $OUT/$D.solution.def -multiNetVerbose HIGH -dbVerbose MIDDLE -reportFinalUnresolvedNets 1 $*"
echo "$CMD" > $OUT/cmdline.txt
sha256sum $BIN > $OUT/binary.sha256
START=$(date -Is)
( cd $OUT && /usr/bin/time -v nice -n 10 $CMD ) > $OUT/$D.log 2>&1
RC=$?
{ grep -q "unrecognised option" $OUT/$D.log || ! grep -q "total score" $OUT/$D.log; } && RC=3  # refused option or no final score
END=$(date -Is)
PEAK=$(grep "Maximum resident" $OUT/$D.log | awk '{print int($NF/1048576)}')
mkdir -p $P/results/phase9/runs/$D/$V
printf "%s\t%s\t%s\t%s\t%s\t%s\tpeakGB=%s\t%s\n" "$D" "$V" "$START" "$END" "$RC" "$(cut -c1-16 $OUT/binary.sha256)" "$PEAK" "$CMD" >> $P/results/phase9/manifest.tsv
cp $OUT/$D.log $OUT/cmdline.txt $P/results/phase9/runs/$D/$V/ 2>/dev/null
cp $OUT/$D.solution.def.timing.csv $P/results/phase9/runs/$D/$V/ 2>/dev/null
[ -s $OUT/$D.solution.def.census.csv ] && gzip -c $OUT/$D.solution.def.census.csv > $P/results/phase9/runs/$D/$V/census.csv.gz
echo "$D $V rc=$RC peak=${PEAK}G $START -> $END"
exit $RC
