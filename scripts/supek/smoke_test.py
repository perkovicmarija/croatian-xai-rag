"""Smoke test on Supek: Croatian generation + log-prob sufficiency score.

The context below is INVENTED and only checks that the model works; it is not official legal text.
Prompts stay in Croatian because the task is Croatian.

Run inside the vLLM container (via scripts/supek/smoke_test.pbs):
    python3 scripts/supek/smoke_test.py --model Qwen/Qwen3.5-9B
"""

import argparse
import json
import math
import time
from pathlib import Path

from vllm import LLM, SamplingParams

SUFFICIENT_EVIDENCE = [
    "Članak 12. (1) Zahtjev za upis promjene podnosi se nadležnom uredu u roku od "
    "30 dana od dana nastanka promjene.",
    "Članak 13. (1) Uz zahtjev se prilaže dokaz o uplati upravne pristojbe.",
]
INSUFFICIENT_EVIDENCE = [SUFFICIENT_EVIDENCE[1]]
QUESTION = "U kojem se roku podnosi zahtjev za upis promjene?"


def context(evidence):
    return "\n".join(f"[D{i + 1}] {d}" for i, d in enumerate(evidence))


def answer_messages(evidence):
    return [
        {"role": "system", "content": "Odgovaraš isključivo na hrvatskom jeziku, samo na temelju "
         "danih dokumenata. Ako dokumenti ne sadrže odgovor, reci da ne znaš."},
        {"role": "user", "content": f"Dokumenti:\n{context(evidence)}\n\nPitanje: {QUESTION}\n"
         "Odgovori jednom rečenicom i navedi oznaku dokumenta, npr. [D1]."},
    ]


def sufficiency_messages(evidence):
    return [
        {"role": "user", "content": f"Dokumenti:\n{context(evidence)}\n\nPitanje: {QUESTION}\n\n"
         "Sadrže li dokumenti dovoljno informacija za točan odgovor na pitanje? "
         "Odgovori samo jednom riječju: DA ili NE."},
    ]


def sufficiency_score(output):
    """P(DA) / (P(DA) + P(NE)) from the top-k log-probabilities of the first token."""
    top = output.outputs[0].logprobs[0]
    p_yes = p_no = 0.0
    for lp in top.values():
        tok = (lp.decoded_token or "").strip().upper()
        if tok.startswith("DA"):
            p_yes += math.exp(lp.logprob)
        elif tok.startswith("NE"):
            p_no += math.exp(lp.logprob)
    if p_yes + p_no == 0:
        return None
    return p_yes / (p_yes + p_no)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--max-model-len", type=int, default=8192)
    ap.add_argument("--out", default="results/smoke")
    args = ap.parse_args()

    t0 = time.time()
    llm = LLM(model=args.model, dtype="bfloat16", max_model_len=args.max_model_len,
              gpu_memory_utilization=0.90, enable_prefix_caching=True, seed=42)
    t_load = time.time() - t0

    kw = {"enable_thinking": False}
    gen = SamplingParams(temperature=0.0, max_tokens=128)
    score = SamplingParams(temperature=0.0, max_tokens=1, logprobs=20)

    t1 = time.time()
    ans = llm.chat(answer_messages(SUFFICIENT_EVIDENCE), gen, chat_template_kwargs=kw)
    ans_missing = llm.chat(answer_messages(INSUFFICIENT_EVIDENCE), gen, chat_template_kwargs=kw)
    s_suff = sufficiency_score(llm.chat(sufficiency_messages(SUFFICIENT_EVIDENCE), score,
                                        chat_template_kwargs=kw)[0])
    s_insuff = sufficiency_score(llm.chat(sufficiency_messages(INSUFFICIENT_EVIDENCE), score,
                                          chat_template_kwargs=kw)[0])
    t_inf = time.time() - t1

    result = {
        "model": args.model,
        "load_s": round(t_load, 1),
        "inference_s": round(t_inf, 2),
        "answer_with_evidence": ans[0].outputs[0].text.strip(),
        "answer_without_evidence": ans_missing[0].outputs[0].text.strip(),
        "sufficiency_with_evidence": s_suff,
        "sufficiency_without_evidence": s_insuff,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{args.model.replace('/', '__')}.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
