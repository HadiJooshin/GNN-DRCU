#!/bin/bash
# Phase 11 B online task: 3 feature sets in parallel (3 x 8 threads = 24), primary label then secondary.
cd /home/hadi/drcu/nnproj/scripts
L=../results/phase11/logs
for lab in y_in2 y_unres; do
  for f in pre route routeonly; do
    nice -n 10 python p11_gbdt.py --label $lab --feats $f --threads 8 > $L/gbdt_${lab}_${f}.log 2>&1 &
  done
  wait
done
echo "ALL DONE $(date -Is)" >> $L/gbdt_driver.log
