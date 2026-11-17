# croatian-xai-rag

Master's thesis project: reliability and explainability of retrieval-augmented generation (RAG)
over official Croatian guidance (EU funding call Q&A, tax opinions). Contributions: CroER-Bench (evaluation set), XES-RAG (abstention
decision with evidence attribution), and an experimental analysis.

Start with `CLAUDE.md` and `docs/plan.md`.

## Layout

| Location | Contents |
| --- | --- |
| GitHub (this repository) | code, configs, docs, annotations (`data/annotations`), thesis notes |
| Supek home `~/croatian-xai-rag` | clone of this repository |
| Supek scratch `/lustre/scratch/mperkovi2` | container, models (`hf_cache`), large results |

## Laptop

```
uv sync --extra embed
uv run pytest
```

## Supek

```
cd ~/croatian-xai-rag
qsub scripts/supek/smoke_test.pbs
qstat -u mperkovi2
cat smoke_test.o*
```

Models: `configs/models.yaml`. vLLM is pinned to v0.32.0-cu129 because the Supek driver (565) does
not support CUDA 13. More in `docs/supek.md`.
