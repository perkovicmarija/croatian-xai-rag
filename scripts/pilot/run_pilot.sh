#!/bin/bash
# The whole pilot chain, run from the repository root on the login node. Steps that need a GPU
# are submitted as PBS jobs; the script waits for them. Every LLM call is cached, so a rerun
# only does what is missing.
#   scripts/pilot/run_pilot.sh RUN [question ids...]     (no ids = all 30 pilot questions)
# Prerequisites: lemmas (scripts/supek/lemmatize.pbs), embeddings, reranker scores (optional).
set -euo pipefail
RUN=${1:?usage: run_pilot.sh RUN [question ids...]}
shift || true
QS="$*"
WORK=/lustre/scratch/mperkovi2
SIF=$WORK/containers/vllm-0.32.0-cu129.sif
DEV=$WORK/venvs/dev/bin/python
PILOT_PY="apptainer exec -B /lustre --env PYTHONPATH=$PWD/src $SIF $WORK/venvs/pilot/bin/python"
SCEN=data/processed/scenarios/pilot
[ -n "$QS" ] && SCEN=data/processed/scenarios/$RUN
echo "== 1. scenarios -> $SCEN"
if [ -n "$QS" ]; then
  PYTHONPATH=src $DEV -m croer.data.scenarios --questions $QS --out "$SCEN"
else
  PYTHONPATH=src $DEV -m croer.data.scenarios --pilot --out "$SCEN"
fi
echo "== 2. generation (PBS)"
JOB=$(qsub -v RUN="$RUN",QUESTIONS="${QS// /+}",SCENARIOS="$SCEN/scenarios.jsonl" scripts/supek/pilot_generate.pbs)
echo "job $JOB"
while qstat "$JOB" >/dev/null 2>&1; do sleep 60; done
grep -h "FAILED" pilot_gen.o"${JOB%%.*}" && { echo "generation failed"; exit 1; } || true
echo "== 3. judge (login node, Azure)"
apptainer exec -B /lustre --env PYTHONPATH="$PWD/src" "$SIF" python3 scripts/pilot/judge_answers.py --run "$RUN"
echo "== 4. analysis"
$PILOT_PY scripts/pilot/analyze.py --run "$RUN" --scenarios "$SCEN/scenarios.jsonl"
