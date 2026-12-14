#!/bin/bash
# The whole pilot chain, run from the repository root on the login node. Steps that need a GPU
# are submitted as PBS jobs; the script waits for them. Every LLM call is cached, so a rerun
# only does what is missing.
#   scripts/pilot/run_pilot.sh RUN [question ids...]     (no ids = all 30 pilot questions)
# Environment: PROMPT (pilot-v1 | pilot-v2), MAX_TOKENS (256), MODELS ("qwen gemma eurollm"),
# CORRECT_THRESHOLD for the analysis (1.0). Models with tensor_parallel_size 2 (qwen27) run in
# their own 2-GPU job, in parallel with the others.
# Prerequisites: lemmas (scripts/supek/lemmatize.pbs), embeddings, reranker scores (optional).
set -euo pipefail
RUN=${1:?usage: run_pilot.sh RUN [question ids...]}
shift || true
QS="$*"
WORK=${WORK:-/lustre/scratch/$USER}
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
PROMPT=${PROMPT:-pilot-v1}; MAX_TOKENS=${MAX_TOKENS:-256}; MODELS=${MODELS:-"qwen gemma eurollm"}
SMALL=""; BIG=""
for M in $MODELS; do
  if [ "$M" = "qwen27" ]; then BIG="$BIG $M"; else SMALL="$SMALL $M"; fi
done
JOBS=""
VARS="RUN=$RUN,QUESTIONS=${QS// /+},SCENARIOS=$SCEN/scenarios.jsonl,PROMPT=$PROMPT,MAX_TOKENS=$MAX_TOKENS"
if [ -n "${SMALL// /}" ]; then
  SM=$(echo $SMALL | tr ' ' '+')
  JOBS="$JOBS $(qsub -v "$VARS",MODELS_PLUS="$SM" scripts/supek/pilot_generate.pbs)"
fi
if [ -n "${BIG// /}" ]; then
  BM=$(echo $BIG | tr ' ' '+')
  JOBS="$JOBS $(qsub -l select=1:ncpus=16:ngpus=2:mem=128GB -l walltime=04:00:00 \
    -v "$VARS",MODELS_PLUS="$BM" scripts/supek/pilot_generate.pbs)"
fi
echo "jobs $JOBS"
for J in $JOBS; do
  while qstat "$J" >/dev/null 2>&1; do sleep 60; done
  grep -h "FAILED" pilot_gen.o"${J%%.*}" && { echo "generation failed ($J)"; exit 1; } || true
done
echo "== 3. judge (login node, Azure)"
apptainer exec -B /lustre --env PYTHONPATH="$PWD/src" "$SIF" python3 scripts/pilot/judge_answers.py --run "$RUN"
echo "== 4. analysis"
$PILOT_PY scripts/pilot/analyze.py --run "$RUN" --scenarios "$SCEN/scenarios.jsonl" \
  --correct-threshold "${CORRECT_THRESHOLD:-1.0}"
