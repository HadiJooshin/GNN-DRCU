#!/bin/bash
# Phase 3 launcher: 4 baseline workers x 6 threads + 2 MLP workers x 2 threads = 28 threads (budget 32).
cd "$(dirname "$0")"; L=../results/phase3/logs; mkdir -p $L
PY="nice -n 10 ../.venv/bin/python -W ignore"
export OMP_NUM_THREADS=6
$PY phase3_base.py --protocol lofo   --folds F1,F2,F3,F4 --threads 6 --gpu 0 > $L/base_lofo_a.log 2>&1 &
$PY phase3_base.py --protocol lofo   --folds F5,F6,F7,F8 --threads 6 --gpu 1 > $L/base_lofo_b.log 2>&1 &
$PY phase3_base.py --protocol lofo19 --threads 6 --gpu 0 > $L/base_lofo19.log 2>&1 &
$PY phase3_base.py --protocol lofo18 --threads 6 --gpu 1 > $L/base_lofo18.log 2>&1 &
OMP_NUM_THREADS=2 $PY phase3_mlp.py --protocols lofo,lofo19,within --gpu 0 > $L/mlp_a.log 2>&1 &
OMP_NUM_THREADS=2 $PY phase3_mlp.py --protocols lofo18,x19to18,x18to19 --gpu 1 > $L/mlp_b.log 2>&1 &
wait
echo ALLDONE
