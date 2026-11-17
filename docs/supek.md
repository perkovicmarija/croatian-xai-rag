# Supek: okruženje i česte naredbe

## Pristup

- Prijava: `ssh supek` s laptopa (alias u `C:\Users\marij\.ssh\config` →
  `mperkovi2@login-gpu.hpc.srce.hr`, ključ `id_ed25519`).
- Upravljanje računom i ključevima: computing.srce.hr (projekt "Earth Foundation Model",
  grupa `NR-2026-10-022`). Podrška: computing@srce.hr.
- VS Code: Remote-SSH → `supek`, mapa `/lustre/home/mperkovi2/croatian-xai-rag`.
- GitHub sa Supeka: ključ `~/.ssh/id_ed25519` (bez lozinke, samo za GitHub).

## Putanje

| Što | Gdje |
| --- | --- |
| Kod (git) | `~/croatian-xai-rag` = `/lustre/home/mperkovi2/croatian-xai-rag` |
| Veliki podaci | `$WORK=/lustre/scratch/mperkovi2` |
| vLLM kontejner | `$WORK/containers/vllm-0.32.0-cu129.sif` (11 GB) |
| Modeli | `$HF_HOME=$WORK/hf_cache` (oko 58 GB) |
| Projektna mapa (trajnija, pitati mentoricu) | `/lustre/group/NR-2026-10-022` |

Varijable `WORK`, `HF_HOME`, `APPTAINER_CACHEDIR` i `APPTAINER_TMPDIR` postavljene su u `~/.bashrc`.
Za scratch nije provjereno briše li se povremeno: na njemu drži samo ono što se može ponovno skinuti.

## Hardver i softver

- GPU čvorovi: NVIDIA A100-SXM4-40GB, driver 565.57.01 (CUDA 12.7).
- Apptainer 1.3.3. Moduli s PyTorchom su prestari (2.0), pa se ne koriste.
- vLLM 0.32.0 u kontejneru, huggingface_hub 2.2.0 (`hf` CLI).
- Zašto ne noviji vLLM: od v0.33.0 izlazi samo za CUDA 13.0, što traži driver 580+.

## PBS: slanje poslova

```
qsub scripts/supek/smoke_test.pbs     # pošalji posao
qstat -u mperkovi2                    # Q = čeka, R = izvodi se
qstat -f <ID> | grep -i comment       # zašto čeka
qalter -m e -M marija.perkovic@fer.hr <ID>   # mail kad završi
qdel <ID>                             # prekini posao
cat <ime>.o<ID>                       # izlaz posla
```

Predložak zaglavlja za GPU posao:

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
apptainer exec --nv -B /lustre "$SIF" python3 ...
```

Za veći model (npr. Qwen3.5-27B ili Gemma 4 31B u bf16) traži `ngpus=2` i u vLLM-u
`tensor_parallel_size=2`.

## Dodatni Python paketi uz kontejner

Kontejner se ne mijenja. Ako GPU dio treba paket kojeg nema (npr. `faiss-cpu`, `rank-bm25`),
napravi venv na scratchu koji vidi pakete kontejnera:

```
apptainer exec -B /lustre $SIF python3 -m venv --system-site-packages $WORK/venvs/rag
apptainer exec -B /lustre $SIF $WORK/venvs/rag/bin/pip install faiss-cpu rank-bm25
apptainer exec --nv -B /lustre $SIF $WORK/venvs/rag/bin/python skripta.py
```

## Poznate zamke

- Lijepljenje više redova odjednom u terminal zna spojiti dvije naredbe u jedan red. Lijepi naredbu
  po naredbu.
- Upozorenje `xattr ... ENOTSUP` pri `apptainer pull` je bezazleno (Lustre).
- Računski čvorovi koriste samo već skinute modele (`HF_HUB_OFFLINE=1`). Novi model najprije skini
  na login čvoru:
  `apptainer exec -B /lustre $SIF hf download <hf_id>`.
- Login čvor je zajednički: VS Code i Claude Code smiju uređivati i pokretati kratke naredbe, ali
  modeli idu isključivo kroz `qsub`.
