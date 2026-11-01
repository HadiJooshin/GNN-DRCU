#!/bin/bash
# Phase 5: 6 GPU lanes x 2 threads + 3 GBDT workers x 6 threads = 30 threads (budget 32).
cd "$(dirname "$0")"; L=../results/phase5/logs; mkdir -p $L
NN="nice -n 10 ../.venv/bin/python -W ignore phase4_nn.py --protocol lofo19 --kind sage --residual"
GB="nice -n 10 ../.venv/bin/python -W ignore phase5_gbdt.py --threads 6"
R5=../data/preds/phase5
agg() { local gpu=$1 tag=$2; shift 2; for Ld in 1 2; do $NN --gpu $gpu "$@" --layers $Ld --pred-root $R5/y_persist12 \
  --name sage_res_${tag}_L$Ld > $L/nn_${tag}_L$Ld.log 2>&1; done; }
export OMP_NUM_THREADS=2
agg 0 mean --agg mean &
agg 0 wmean --agg wmean &
agg 0 max --agg max &
agg 1 top32 --topk 32 &
agg 1 top64 --topk 64 &
( for lab in y_resolved y_any; do for k in sage mlp; do nice -n 10 ../.venv/bin/python -W ignore phase4_nn.py --protocol lofo19 \
    --kind $k --residual --gpu 1 --label $lab --pred-root $R5/$lab --use-selection ../data/preds/phase4 > $L/nn_${lab}_${k}_res.log 2>&1; done; done ) &
export OMP_NUM_THREADS=6
$GB --label y_persist12 --protocol lofo19 --models gbdt_nbr_res,gbdt_nb1_res,gbdt_nbsize_res > $L/gbdt_a.log 2>&1 &
( $GB --label y_persist12 --protocol lofo19 --models gbdt_nbarea_res,gbdt_nbr_nodeg_res; \
  $GB --label y_persist12 --protocol lofo18 --models gbdt ) > $L/gbdt_b.log 2>&1 &
( $GB --label y_resolved --protocol lofo19 --models gbdt,gbdt_nbr_res; \
  $GB --label y_any --protocol lofo19 --models gbdt,gbdt_nbr_res ) > $L/gbdt_c.log 2>&1 &
wait; echo ALLDONE
