#!/bin/bash
# Run baseline Dr. CU on one ISPD design with the NN-project dumps, sequentially and niced.
# Usage: run_design.sh <design> [extra router args...]
# Output: /home/hadi/drcu/run/nn_v1/<design>/ (never overwrites: refuses if the dir exists).
# Appends one line per run to nnproj/results/runs/manifest.tsv and copies small artifacts
# (log, timing, gzipped census) into nnproj/results/runs/<design>/.
set -u
D=$1; shift
BIN=/home/hadi/drcu/build/ispd19dr
B=/home/hadi/drcu/DART/benchmarks/ispd/$D
OUT=${OUTDIR:-/home/hadi/drcu/run/nn_v1/$D}
G=$B/$D.input.guide; [ -e $G ] || G=$B/$D.guide
P=/home/hadi/drcu/nnproj
[ -e "$OUT" ] && { echo "refusing: $OUT exists"; exit 2; }
# Rough RSS model from earlier runs (test9: ~51 GB at 895k nets) plus 15 GB headroom.
NETS=$(grep -m1 -E "^NETS [0-9]+" $B/$D.input.def | awk '{print $2}')
NEED=$(( NETS * 60 / 1000000 + 15 ))
while :; do
  AVAIL=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo)
  [ "$AVAIL" -ge "$NEED" ] && break
  echo "$(date +%T) waiting for memory: avail=${AVAIL}G need=${NEED}G"; sleep 300
done
mkdir -p $OUT
CMD="$BIN -lef $B/$D.input.lef -def $B/$D.input.def -guide $G -threads 8 -tat 2000000000 -output $OUT/$D.solution.def -multiNetVerbose HIGH -dbVerbose MIDDLE -dumpNetPinsFile $OUT/$D.pins.csv $*"
echo "$CMD" > $OUT/cmdline.txt
sha256sum $BIN > $OUT/binary.sha256
START=$(date -Is)
( cd $OUT && /usr/bin/time -v nice -n 10 $CMD ) > $OUT/$D.log 2>&1
RC=$?
END=$(date -Is)
PEAK=$(grep "Maximum resident" $OUT/$D.log | awk '{print int($NF/1048576)}')
printf "%s\t%s\t%s\t%s\t%s\tpeakGB=%s\t%s\t%s\n" "$D" "$START" "$END" "$RC" "$(cut -c1-16 $OUT/binary.sha256)" "$PEAK" "$OUT" "$CMD" >> $P/results/runs/manifest.tsv
mkdir -p $P/results/runs/$D
cp $OUT/$D.log $OUT/cmdline.txt $P/results/runs/$D/ 2>/dev/null
cp $OUT/$D.solution.def.timing.csv $P/results/runs/$D/ 2>/dev/null
[ "$(head -2 $OUT/$D.solution.def.census.csv 2>/dev/null | wc -l)" -ge 2 ] && gzip -c $OUT/$D.solution.def.census.csv > $P/results/runs/$D/census.csv.gz
echo "$D rc=$RC peak=${PEAK}G $START -> $END"
exit $RC
