"""Probni test modela na Supeku: generiranje na hrvatskom + log-prob ocjena dostatnosti.

Kontekst je IZMIŠLJEN i služi samo za provjeru da model radi; nije službeni tekst propisa.

Pokretanje (unutar vLLM kontejnera, preko scripts/supek/smoke_test.pbs):
    python3 scripts/supek/smoke_test.py --model Qwen/Qwen3.5-9B
"""

import argparse
import json
import math
import time
from pathlib import Path

from vllm import LLM, SamplingParams

DOKAZI_DOSTATNI = [
    "Članak 12. (1) Zahtjev za upis promjene podnosi se nadležnom uredu u roku od "
    "30 dana od dana nastanka promjene.",
    "Članak 13. (1) Uz zahtjev se prilaže dokaz o uplati upravne pristojbe.",
]
DOKAZI_NEDOSTATNI = [DOKAZI_DOSTATNI[1]]
PITANJE = "U kojem se roku podnosi zahtjev za upis promjene?"


def kontekst(dokazi):
    return "\n".join(f"[D{i + 1}] {d}" for i, d in enumerate(dokazi))


def poruka_odgovor(dokazi):
    return [
        {"role": "system", "content": "Odgovaraš isključivo na hrvatskom jeziku, samo na temelju "
         "danih dokumenata. Ako dokumenti ne sadrže odgovor, reci da ne znaš."},
        {"role": "user", "content": f"Dokumenti:\n{kontekst(dokazi)}\n\nPitanje: {PITANJE}\n"
         "Odgovori jednom rečenicom i navedi oznaku dokumenta, npr. [D1]."},
    ]


def poruka_dostatnost(dokazi):
    return [
        {"role": "user", "content": f"Dokumenti:\n{kontekst(dokazi)}\n\nPitanje: {PITANJE}\n\n"
         "Sadrže li dokumenti dovoljno informacija za točan odgovor na pitanje? "
         "Odgovori samo jednom riječju: DA ili NE."},
    ]


def ocjena_dostatnosti(izlaz):
    """P(DA) / (P(DA) + P(NE)) iz top-k log-vjerojatnosti prvog tokena."""
    top = izlaz.outputs[0].logprobs[0]
    p_da = p_ne = 0.0
    for lp in top.values():
        tok = (lp.decoded_token or "").strip().upper()
        if tok.startswith("DA"):
            p_da += math.exp(lp.logprob)
        elif tok.startswith("NE"):
            p_ne += math.exp(lp.logprob)
    if p_da + p_ne == 0:
        return None
    return p_da / (p_da + p_ne)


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
    odgovor = llm.chat(poruka_odgovor(DOKAZI_DOSTATNI), gen, chat_template_kwargs=kw)
    odgovor_bez = llm.chat(poruka_odgovor(DOKAZI_NEDOSTATNI), gen, chat_template_kwargs=kw)
    s_dost = ocjena_dostatnosti(llm.chat(poruka_dostatnost(DOKAZI_DOSTATNI), score,
                                         chat_template_kwargs=kw)[0])
    s_nedost = ocjena_dostatnosti(llm.chat(poruka_dostatnost(DOKAZI_NEDOSTATNI), score,
                                           chat_template_kwargs=kw)[0])
    t_inf = time.time() - t1

    rezultat = {
        "model": args.model,
        "load_s": round(t_load, 1),
        "inference_s": round(t_inf, 2),
        "odgovor_dostatni": odgovor[0].outputs[0].text.strip(),
        "odgovor_nedostatni": odgovor_bez[0].outputs[0].text.strip(),
        "dostatnost_kad_ima_dokaz": s_dost,
        "dostatnost_kad_nema_dokaza": s_nedost,
    }
    print(json.dumps(rezultat, ensure_ascii=False, indent=2))

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{args.model.replace('/', '__')}.json").write_text(
        json.dumps(rezultat, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
