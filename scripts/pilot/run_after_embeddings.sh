#!/bin/bash
# Unattended chain on the login node (runs with nohup, independent of the SSH session):
# wait for the BGE-M3 embeddings, cancel the remaining embedding jobs, then build the pilot
# candidates, the Luna evidence draft and data/interim/pilot_review.md. No git commits.
# Log: data/interim/run_after_embeddings.log
cd "$(dirname "$0")/../.."
EMB=results/embeddings/bge-m3/meta.json
SIF=$WORK/containers/vllm-0.32.0-cu129.sif
PY=$WORK/venvs/dev/bin/python
echo "$(date) waiting for $EMB"
until [ -f "$EMB" ]; do
  if ! qstat -u "$USER" | grep -q "embed_"; then echo "$(date) no embedding job left and no output"; exit 1; fi
  sleep 60
done
sleep 30  # let the job finish writing
for j in $(qstat -u "$USER" | grep "embed_" | cut -d. -f1); do qdel "$j"; echo "cancelled $j"; done
echo "$(date) embeddings: $(cat $EMB | tr -d '\n')"
PYTHONPATH=src $PY scripts/analysis/cross_call_semantic_pairs.py || echo "semantic pairs failed"
PYTHONPATH=src $PY scripts/pilot/evidence_draft.py candidates || exit 1
apptainer exec -B /lustre --env PYTHONPATH="$PWD/src" "$SIF" python3 scripts/pilot/evidence_draft.py judge || exit 1
PYTHONPATH=src $PY scripts/pilot/review_file.py || exit 1
echo "$(date) done: data/interim/pilot_review.md (not committed yet)"
