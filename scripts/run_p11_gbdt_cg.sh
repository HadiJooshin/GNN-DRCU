#!/bin/bash
# Phase 11 B online task + conflict-graph features: 2 feature sets x 2 labels in parallel (4 x 4 threads = 16;
# the neural runs use 6 more -> 22 <= 24).
cd /home/hadi/drcu/nnproj/scripts
L=../results/phase11/logs
for lab in y_in2 y_unres; do
  for f in routecg routeonlycg; do
    nice -n 10 python p11_gbdt.py --label $lab --feats $f --threads 4 > $L/gbdt_${lab}_${f}.log 2>&1 &
  done
done
wait
echo "ALL DONE $(date -Is)" >> $L/gbdt_cg_driver.log
