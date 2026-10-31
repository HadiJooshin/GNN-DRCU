#!/bin/bash
# Build datasets for every finished run that has no dataset yet; copy meta JSON to results/dataset/.
P=/home/hadi/drcu/nnproj; cd $P; mkdir -p results/dataset
D_PITCH=${D_PITCH:-0}
for d in $(awk -F'\t' 'NR>1 && $4==0 {print $1"\t"$7}' results/runs/manifest.tsv | sort -u | tr '\t' '|'); do
  D=${d%%|*}; RUN=${d##*|}
  case $RUN in *pinsonly) continue;; esac
  [ -e data/$D/meta_d${D_PITCH}.json ] && continue
  .venv/bin/python scripts/build_dataset.py $D --run $RUN --d $D_PITCH || { echo "FAILED $D"; continue; }
done
# test9: labels/guides from run0722 (same config, verified deterministic), pins from the pins-only run
if [ ! -e data/ispd19_test9/meta_d${D_PITCH}.json ]; then
  .venv/bin/python scripts/build_dataset.py ispd19_test9 --run /home/hadi/drcu/run/run0722/9t9_baseline \
    --pins /home/hadi/drcu/run/nn_v1/ispd19_test9_pinsonly/ispd19_test9.pins.csv --d $D_PITCH
fi
cp data/*/meta_d${D_PITCH}.json results/dataset/ 2>/dev/null
for f in data/*/meta_d${D_PITCH}.json; do cp $f results/dataset/$(basename $(dirname $f))_meta_d${D_PITCH}.json; done
rm -f results/dataset/meta_d*.json
