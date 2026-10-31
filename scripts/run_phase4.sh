#!/bin/bash
# Phase 4 neural runs: per GPU 4 lanes x 2 threads (GPU0 = lofo19, GPU1 = lofo18). GBDT controls run separately.
cd "$(dirname "$0")"; L=../results/phase4/logs; mkdir -p $L
PY="nice -n 10 ../.venv/bin/python -W ignore phase4_nn.py"
export OMP_NUM_THREADS=2
lane() { local proto=$1 gpu=$2; shift 2; for spec in "$@"; do k=${spec%:*}; r=${spec#*:}; \
  $PY --protocol $proto --kind $k $([ "$r" = res ] && echo --residual) --gpu $gpu > $L/nn_${proto}_${k}_${r}.log 2>&1; done; }
for pg in "lofo19 0" "lofo18 1"; do set -- $pg
  lane $1 $2 mlp:plain gat:plain &
  lane $1 $2 mlp:res gat:res &
  lane $1 $2 sage:plain gcn:plain &
  lane $1 $2 sage:res gcn:res &
done
wait; echo ALLDONE
