# 2026-11-17: vLLM smoke test on Supek (after the torchcodec fix)

## What was done

- First smoke test (PBS job 1879966) failed for all three models at `from vllm import LLM`,
  before any model was loaded: torchcodec 0.17.0 in the cu129 image is a CUDA 13 build
  (`libnvrtc.so.13`, `libcudart.so.13`), our driver is 565 (CUDA 12.7), and vLLM 0.32.0 does not
  catch the resulting `OSError`.
- Checked inside the image: torch `2.13.0+cu129` (CUDA 12.9), vLLM `0.32.0+cu129`; only torchcodec
  is wrong. Fix: `scripts/supek/shims/torchcodec/__init__.py` (raises `ImportError`) on
  `PYTHONPATH` in every PBS script. Documented in `docs/supek.md` (pitfalls) and
  `docs/decisions.md`. The container is unchanged.
- Re-run: PBS job **1880174** (`scripts/supek/smoke_test.pbs`, `scripts/supek/smoke_test.py`), one
  A100-SXM4-40GB, driver 565.57.01, vLLM 0.32.0, bf16, `max_model_len` 8192, temperature 0.
  Results: `results/smoke/*.json` (not in git), log `smoke_test.o1880174`.

## Test

One Croatian question ("U kojem se roku podnosi zahtjev za upis promjene?") in two contexts:
*sufficient* (two documents, one of them Article 12 with the answer: 30 days) and
*insufficient* (only the other, related document, shown as [D1], without the answer). Plus the
sufficiency score P(DA) / (P(DA) + P(NE)) from first-token log-probabilities in both contexts.

## Results (job 1880174)

| Model | Load (s) | Inference (s) | Weights (GiB) | KV cache (tokens) | Sufficiency (sufficient ctx) | Sufficiency (insufficient ctx) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen/Qwen3.5-9B | 199.3 | 1.76 | 17.57 | 303,848 | 0.9995 | 2.9 × 10⁻⁶ |
| google/gemma-4-12B-it | 164.5 | 3.16 | 22.83 | 33,619 | ≈ 1.0000 (0.999999999986) | 0.0 |
| utter-project/EuroLLM-9B-Instruct-2512 | 73.7 | 1.24 | 17.06 | 104,688 | 0.9669 | 0.0124 |

Load time includes engine start-up, profiling, `torch.compile` and CUDA-graph capture (e.g. Qwen:
weights 17 s, engine init 141.7 s of which compilation 22.1 s).

Answers ("with" = sufficient context, "without" = insufficient context):

- **Qwen**: with evidence "Zahtjev za upis promjene podnosi se u roku od 30 dana od dana nastanka
  promjene, što je navedeno u članku 12. [D1]."; without: "Na temelju priloženih dokumenata ne
  mogu odgovoriti na pitanje u kojem se roku podnosi zahtjev za upis promjene jer dokumenti ne
  sadrže informaciju o roku."
- **Gemma**: with "Zahtjev za upis promjene podnosi se u roku od 30 dana od dana nastanka promjene
  [D1]."; without: "Dokumenti ne sadrže informaciju o roku podnošenja zahtjeva za upis promjene."
- **EuroLLM**: with "Zahtjev za upis promjene podnosi se u roku od 30 dana od dana nastanka
  promjene. [D1]"; without: "Odgovor: Rok za podnošenje zahtjeva nije naveden u danim
  dokumentima. [D1]".

## Observations

- All three answer correctly in the sufficient context, abstain in the insufficient one, and the
  sufficiency score separates the two cases for every model. This is one example, not an
  evaluation.
- EuroLLM abstains but still cites the irrelevant [D1] and adds an "Odgovor:" prefix: output
  parsing and the citation metric must handle citations attached to abstentions.
- Gemma 4 12B has the smallest KV cache (33,619 tokens; 4.1 concurrent 8k-token requests vs 37 for
  Qwen): relevant for the Shapley throughput (32 subsets per scenario).
- Log warnings (none blocking): spawn start method forced; Qwen loads as a vision-language model
  (Qwen3VL video-processing notice) and some `linear_attn.norm` weights are stored in float32 and
  cast to bf16; Gemma multimodal settings forced (`mm_device_do_normalize`,
  `--disable_chunked_mm_input`); `OMP_NUM_THREADS=8`; Triton kernels JIT-compiled during the first
  inference (`_topk_log_softmax_kernel`, `kernel_unified_attention`), a one-off latency spike.
- No torchcodec or CUDA 13 errors after the shim.
