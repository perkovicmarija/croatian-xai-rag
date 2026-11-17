# croatian-xai-rag

Diplomski rad: procjena pouzdanosti i objašnjivosti RAG sustava nad hrvatskim propisima.
Doprinosi: CroER-Bench (evaluacijski skup), XES-RAG (odluka o suzdržavanju uz atribuciju dokaza),
eksperimentalna analiza.

## Gdje je što

| Mjesto | Sadržaj |
| --- | --- |
| GitHub (ovaj repozitorij) | kod, konfiguracije, anotacije (`data/annotations`) |
| Supek home `~/croatian-xai-rag` | klon repozitorija |
| Supek scratch `/lustre/scratch/mperkovi2` | kontejner, modeli (`hf_cache`), veliki rezultati |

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

Modeli: `configs/models.yaml`. vLLM je zaključan na v0.32.0-cu129 jer Supek driver (565)
ne podržava CUDA 13.
