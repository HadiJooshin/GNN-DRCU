#!/bin/bash
# Phase 10 driver: GPU queue 0, GPU queue 1, CPU queue (tuned GBDT). Threads: 4 + 4 + 8 = 16.
# Each job starts only when >= 40 GB RAM is available (shared machine). Logs: results/phase10/logs/<job>.log
set -u
S=/home/hadi/drcu/nnproj/scripts; L=/home/hadi/drcu/nnproj/results/phase10/logs; PY=/home/hadi/drcu/nnproj/.venv/bin/python
PROTO=${PROTO:-lofo19}; TRIALS=${TRIALS:-24}
mkdir -p $L
memgate() { while [ $(free -g | awk '/^Mem:/{print $7}') -lt 40 ]; do sleep 60; done; }
job() {  # job <name> <cmd...>
  local n=$1; shift
  [ -e $L/$n.done ] && return
  memgate; echo "START $n $(date -Is)" >> $L/driver.log
  (cd $S && nice "$@") > $L/$n.log 2>&1; rc=$?
  echo "END $n rc=$rc $(date -Is)" >> $L/driver.log
  [ $rc = 0 ] && touch $L/$n.done
}
q0() { for m in ${Q0:-sage gat gcn}; do job ${PROTO}_$m $PY phase10_nn.py --protocol $PROTO --model $m --trials $TRIALS --gpu 0; done; }
q1() { for m in ${Q1:-hopf mlp sagew}; do job ${PROTO}_$m $PY phase10_nn.py --protocol $PROTO --model $m --trials $TRIALS --gpu 1; done; }
qc() { for f in ${QC:-base+nbr+gc base+nbr base+gc}; do job ${PROTO}_gbdt_${f//+/_} $PY phase10_gbdt.py --protocol $PROTO --feats $f --trials $TRIALS --threads 8; done; }
q0 & sleep 120; q1 & sleep 120; qc & wait
echo "ALL DONE $PROTO $(date -Is)" >> $L/driver.log
