#!/bin/bash
# Phase 11 B online task, neural models (label y_in2): one queue per GPU, 3 CPU threads each.
cd /home/hadi/drcu/nnproj/scripts
L=../results/phase11/logs
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
( for m in gat mlp; do nice -n 10 python p11_nn.py --model $m --gpu 0 > $L/nn_y_in2_$m.log 2>&1; done ) &
( for m in sage gcn; do nice -n 10 python p11_nn.py --model $m --gpu 1 > $L/nn_y_in2_$m.log 2>&1; done ) &
wait; echo "ALL DONE $(date -Is)" >> $L/nn_driver.log
