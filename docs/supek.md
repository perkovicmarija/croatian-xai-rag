# Supek: environment and common commands

## Access

- Login: `ssh supek` from the laptop (alias in `C:\Users\marij\.ssh\config` →
  `mperkovi2@login-gpu.hpc.srce.hr`, key `id_ed25519`).
- Account and keys: computing.srce.hr (supervisor's project "Earth Foundation Model", group
  `NR-2026-10-022`). Support: computing@srce.hr.
- VS Code: Remote-SSH → `supek`, folder `/lustre/home/mperkovi2/croatian-xai-rag`.
- GitHub from Supek: key `~/.ssh/id_ed25519` (no passphrase, GitHub only).
- Hugging Face: no token needed; all three models are public (Gemma 4 is Apache 2.0, not gated).

## Paths

| What | Where |
| --- | --- |
| Code (git) | `~/croatian-xai-rag` = `/lustre/home/mperkovi2/croatian-xai-rag` |
| Large data | `$WORK=/lustre/scratch/mperkovi2` |
| vLLM container | `$WORK/containers/vllm-0.32.0-cu129.sif` (11 GB) |
| Models | `$HF_HOME=$WORK/hf_cache` (about 58 GB) |
| Project folder (more permanent; ask the supervisor first) | `/lustre/group/NR-2026-10-022` |

`WORK`, `HF_HOME`, `APPTAINER_CACHEDIR` and `APPTAINER_TMPDIR` are set in `~/.bashrc`.

Storage facts (checked 17 Nov 2026): `/lustre/home` and `/lustre/scratch` are the **same Lustre
filesystem** (`/storage`, 531 TB, 76 % full); no per-user quota is set (`lfs quota`: 90 GB used).
Neither the public Srce wiki nor `/etc/motd` states a purge period or a backup policy for home or
scratch, so **assume neither is backed up** and ask Srce (computing@srce.hr). Keep only
re-creatable things on scratch (container, `hf_cache`, `apptainer_cache`, venvs) and keep a copy
of everything that is not in git elsewhere (raw files, LLM call cache): see "Backup" below.

## Hardware and software

- GPU nodes: NVIDIA A100-SXM4-40GB, driver 565.57.01 (CUDA 12.7).
- Apptainer 1.3.3. The PyTorch environment modules are too old (2.0) and are not used.
- vLLM 0.32.0 inside the container, huggingface_hub 2.2.0 (`hf` CLI).
- Why not a newer vLLM: from v0.33.0 vLLM ships CUDA 13.0 only, which needs driver 580+.

## PBS jobs

```
qsub scripts/supek/smoke_test.pbs     # submit a job
qstat -u mperkovi2                    # Q = queued, R = running
qstat -f <ID> | grep -i comment       # why a job is waiting
qalter -m e -M marija.perkovic@fer.hr <ID>   # email when done
qdel <ID>                             # cancel a job
cat <name>.o<ID>                      # job output
```

GPU job header template:

```
#PBS -q gpu
#PBS -l select=1:ncpus=8:ngpus=1:mem=64GB
#PBS -l walltime=01:00:00
#PBS -j oe
cd "$PBS_O_WORKDIR"
export WORK=/lustre/scratch/mperkovi2
export HF_HOME=$WORK/hf_cache
export HF_HUB_OFFLINE=1
SIF=$WORK/containers/vllm-0.32.0-cu129.sif
SHIMS="$PBS_O_WORKDIR/scripts/supek/shims"     # required, see "torchcodec" below
apptainer exec --nv -B /lustre --env PYTHONPATH="$SHIMS" "$SIF" python3 ...
```

For a larger model (e.g. Qwen3.5-27B or Gemma 4 31B in bf16) request `ngpus=2` and set
`tensor_parallel_size=2` in vLLM.

## Extra Python packages next to the container

The container is never modified. If GPU code needs a package the container lacks (e.g. `faiss-cpu`,
`rank-bm25`), create a venv on scratch that also sees the container's packages:

```
apptainer exec -B /lustre $SIF python3 -m venv --system-site-packages $WORK/venvs/rag
apptainer exec -B /lustre $SIF $WORK/venvs/rag/bin/pip install faiss-cpu rank-bm25
apptainer exec --nv -B /lustre $SIF $WORK/venvs/rag/bin/python script.py
```

## Dev venv for tests on the login node

The login node has only Python 3.6, and neither the container nor the Python module has pytest or
PyMuPDF. A small dev venv on scratch (created 17 Nov 2026, CPU only) is used for tests and lint:

```
module load utils/python/3.12.2
python3 -m venv /lustre/scratch/mperkovi2/venvs/dev
/lustre/scratch/mperkovi2/venvs/dev/bin/pip install pytest pymupdf pyyaml ruff uv
```

Run (from `~/croatian-xai-rag`):

```
PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python -m pytest -q
/lustre/scratch/mperkovi2/venvs/dev/bin/ruff check src tests
```

`uv.lock` is maintained **on Supek** (Marija does not use the laptop for this project; decision
18 Nov 2026) with **uv 0.13.9** from the dev venv (lockfile `revision = 5`):
`/lustre/scratch/mperkovi2/venvs/dev/bin/uv lock`. uv uses its own TLS, so it works from the login
node although the dev venv's Python has no SSL. If uv is ever upgraded, record the new version
here, because the lockfile revision can change.

## Network and Azure

- **Compute nodes have no internet** (job 1880193, 17 Nov 2026: Azure, GitHub and Hugging Face all
  unreachable). Anything that needs the network (Azure calls, downloads of models or packages)
  runs on the login node; it is only network traffic. GPU/CPU jobs use `HF_HUB_OFFLINE=1`.
- The dev venv's Python (module `utils/python/3.12.2`) has **no SSL** on the login node
  (`libssl.so.3` missing), so neither `pip install` nor HTTPS works from it. Use the container's
  Python for HTTPS:
  - Azure scripts: `apptainer exec -B /lustre --env PYTHONPATH=$PWD/src $SIF python3 scripts/azure/probe_judge.py`
    (the container has no `git`; `croer.provenance.git_hash` reads `.git/` directly).
  - New pure-Python packages for the dev venv: download wheels with the container's pip, then
    install offline:
    `apptainer exec -B /lustre,/tmp $SIF python3 -m pip download -d <dir> --only-binary=:all: --python-version 3.12 --platform manylinux2014_x86_64 <pkg>`
    and `/lustre/scratch/mperkovi2/venvs/dev/bin/pip install --no-index --find-links <dir> <pkg>`
    (done 17 Nov 2026 for python-docx 1.2.0 and openpyxl 3.1.5).
- Azure secrets are in `~/croatian-xai-rag/.env` (git-ignored, chmod 600); never print them.

## Docling venv (PDF parsing comparison)

Created 17 Nov 2026 (Marija approved): `$WORK/venvs/docling`, `--system-site-packages` over the
container, docling 2.150.1. Only torch, torchvision and triton are pinned to the container's
versions (`$WORK/venvs/docling-constraints-torch.txt`); pinning every container package made the
install unsolvable, and pinning the nvidia-* packages conflicts because the container's torch
metadata asks for nccl 2.29.7 while vLLM installed 2.30.7 (pip put nccl 2.29.7 into this venv
only). Models (layout heron, TableFormer v1/v2, 857 MB) are in `$WORK/docling_models`, passed via
`DOCLING_ARTIFACTS_PATH`. Run as a CPU job: `qsub scripts/supek/docling_compare.pbs`. The `cpu`
queue can be full for a long time; small jobs fit `cpu-test` (max 1 h, at least 2 CPUs):
`qmove cpu-test <ID>`.

## Pilot venv (lemmatisation, reranker, analysis)

Created 19 Nov 2026 (Marija approved): `$WORK/venvs/pilot`, `--system-site-packages` over the
container; classla 1.1.0 and scikit-learn 1.9.1, with torch, torchvision, triton, transformers
and numpy pinned to the container's versions (`$WORK/venvs/pilot-constraints.txt`):

```
apptainer exec -B /lustre $SIF python3 -m venv --system-site-packages $WORK/venvs/pilot
apptainer exec -B /lustre $SIF $WORK/venvs/pilot/bin/pip install -c $WORK/venvs/pilot-constraints.txt classla scikit-learn
```

CLASSLA Croatian standard model (hr500k: tokenizer, POS, lemmatiser; 614 MB) in
`$WORK/classla_resources`, downloaded on the login node with `classla.download('hr', ...)`.
CLASSLA's model files are full pickles: torch 2.13 needs `TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1`
(set in `croer.retrieval.lemmatize`). Reranker `BAAI/bge-reranker-v2-m3` is in `$HF_HOME`.

## Review venv (annotation review app)

Created 19 Nov 2026 for the Streamlit review app (`docs/review_app.md`): `$WORK/venvs/review` on
the login node's `/usr/bin/python3.11` (has SSL, unlike the `utils/python/3.12.2` module), outside
the container so that the app can call `git`. Installed with uv from the dev venv: streamlit
1.67.0, numpy, pyyaml, pytest.

```
/usr/bin/python3.11 -m venv --without-pip $WORK/venvs/review
$WORK/venvs/dev/bin/uv pip install --python $WORK/venvs/review/bin/python streamlit numpy pyyaml pytest
PYTHONPATH=src $WORK/venvs/review/bin/python -m croer.review data/annotations/pilot_evidence_draft.jsonl
```

## GitHub access from Supek

Since 8 Dec 2026, Supek pushes to GitHub with a **repository deploy key with write access**:
`~/.ssh/id_ed25519_croer`, protected by a passphrase. Srce reported that the earlier key
`~/.ssh/id_ed25519` had no passphrase; it was account-wide, and it was removed from GitHub on
8 Dec 2026.

- `~/.ssh/config` (`Host github.com`) uses only this key, through an ssh-agent on the fixed socket
  `~/.ssh/agent.sock`.
- **Once per session**, in a Supek terminal, run `github-unlock` (`~/bin/github-unlock`). It
  starts the agent if needed and asks for the passphrase. The key then stays unlocked for 12 h on
  that login node.
- While the key is unlocked, `git push` works from every terminal, from the review app and from
  Claude Code. When the key is not unlocked, push fails with `Permission denied (publickey)`: run
  `github-unlock` again.
- Never keep a private key without a passphrase on Supek (Srce's rule for shared systems).

## Known pitfalls

- **torchcodec crashes `import vllm` (fixed 17 Nov 2026 with a shim).** The image
  `vllm-0.32.0-cu129.sif` has torch `2.13.0+cu129` (CUDA 12.9), but torchcodec 0.17.0 inside it
  is a CUDA 13 build: `libtorchcodec_image.so` links `libnvrtc.so.13` and `libcudart.so.13`,
  which driver 565 (CUDA 12.7) cannot provide. Loading it raises `OSError: libnvrtc.so.13: cannot
  open shared object file`. vLLM 0.32.0 guards its torchcodec imports
  (`vllm/multimodal/media/audio.py`, `multimodal/video_decoders/torchcodec.py`,
  `utils/import_utils.py`) only against `ImportError`/`RuntimeError`, so even
  `from vllm import LLM` crashed (smoke test job 1879966, all three models, before any model was
  loaded). Fix: `scripts/supek/shims/torchcodec/__init__.py` raises `ImportError`, and every
  PBS script passes `--env PYTHONPATH=$PBS_O_WORKDIR/scripts/supek/shims` to `apptainer exec`.
  Text generation is unaffected; only audio/video input in vLLM becomes unavailable. The container itself is
  not modified. Quick check on the login node (import only, no GPU):
  `apptainer exec -B /lustre --env PYTHONPATH=$PWD/scripts/supek/shims $SIF python3 -c "from vllm import LLM, SamplingParams"`.
  If another CUDA 13 library fails to load later, stop and investigate rather than adding more
  shims.

- Pasting several lines into the terminal at once can merge two commands into one line. Paste one
  command at a time.
- The `xattr ... ENOTSUP` warning during `apptainer pull` is harmless (Lustre).
- Compute nodes only use models that are already downloaded (`HF_HUB_OFFLINE=1`). Download new
  models on the login node first: `apptainer exec -B /lustre $SIF hf download <hf_id>`.
- The login node is shared: VS Code and Claude Code may edit files and run short commands, but
  models run only through `qsub`.

## Figures (matplotlib in the dev venv)

matplotlib 3.11.2 (with pillow 13.0.0, kiwisolver 1.5.1, pyparsing 3.3.3) was installed into the
dev venv on 9 Dec 2026, with Marija's approval, for `scripts/pilot/make_figures.py`:
`$WORK/venvs/dev/bin/uv pip install --python $WORK/venvs/dev/bin/python matplotlib`.
Run: `PYTHONPATH=src $WORK/venvs/dev/bin/python scripts/pilot/make_figures.py` (login node, CPU,
seconds). Output is byte-identical across runs.

