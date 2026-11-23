#!/bin/bash
# Phase 10 neural queue, fold-parallel: 4 workers (2 per GPU). Each worker runs its model list in order; inside a model,
# workers claim held-out folds through lock files (phase10_nn.py claim()), so a model's 6 folds spread over the workers
# and finished folds are skipped. Heavy list (GAT/SAGE/GCN) and light list (MLP/HopFormer/SAGE-w): one of each per GPU.
# An OOM inside a trial is GPU contention: phase10_nn.py waits and retries the same config (fit_retry).
# A worker starts each model only when >= 30 GB RAM is available (each process uses ~10 GB).
set -u
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True   # less fragmentation on the shared GPUs
S=/home/hadi/drcu/nnproj/scripts; L=/home/hadi/drcu/nnproj/results/phase10/logs; PY=/home/hadi/drcu/nnproj/.venv/bin/python
PROTO=${PROTO:-lofo19}; TRIALS=${TRIALS:-24}
HEAVY=${HEAVY:-gat sage gcn}; LIGHT=${LIGHT:-mlp hopf sagew}
memgate() { while [ $(free -g | awk '/^Mem:/{print $7}') -lt 30 ]; do sleep 60; done; }
worker() {  # worker <gpu> <tag> <models...>
  local gpu=$1 tag=$2; shift 2
  for m in "$@"; do
    memgate; echo "START $PROTO $m gpu$gpu $tag $(date -Is)" >> $L/driver_par.log
    (cd $S && nice $PY phase10_nn.py --protocol $PROTO --model $m --trials $TRIALS --gpu $gpu) >> $L/${PROTO}_${m}_gpu${gpu}${tag}.log 2>&1
    echo "END $PROTO $m gpu$gpu $tag rc=$? $(date -Is)" >> $L/driver_par.log
  done
}
ONLY=${ONLY:-hl}   # h = heavy workers only, l = light only (to restart one queue while the other keeps running)
[[ $ONLY == *h* ]] && { worker 0 h $HEAVY & sleep 90; worker 1 h $HEAVY & sleep 90; }
[[ $ONLY == *l* ]] && { worker 1 l $LIGHT & sleep 90; worker 0 l $LIGHT & }
wait
echo "ALL DONE par $PROTO $(date -Is)" >> $L/driver_par.log
