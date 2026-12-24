"""Two real outputs of Qwen on the test split for the defence (Croatian), from STORED results only.

Nothing new is evaluated: no model, judge or embedding call. The per-context scores, decisions at
the frozen thresholds, the shown passage P1 and the reason R3 are recomputed with the functions of
scripts/main/rq4_eval.py (contexts(): stored signals, frozen models and tau; ReasonR3 fitted on
the train contexts exactly as in evaluate()) and of scripts/main/final_test_eval.py
(score_frozen). Before anything is written they are checked against the stored evaluation:
answered/abstained counts and the R3 confusion of XES abstentions (rq4_eval_test.json) and the
AURC of XES and A3 (final_eval_test.json); a mismatch stops the script.

Selection rule, fixed before the candidates were looked at (24 Dec 2026), first question id in
sorted order among the pooled Qwen test contexts with a question of at most 300 characters (an
answer limit of 400 characters was dropped because it left no candidate for (a): the shortest
qualifying answer has 577 characters; answers are shortened in the table instead):
(a) shown: scenario S0, XES shows the answer, judge score 1, P1 is a gold passage;
(b) abstained: scenario S1, XES abstains, R3 names the designed cause (insufficient evidence),
    judge score below 0.5. A3's decision is reported whatever it is.
The passage excerpt is the sentence of P1 sharing the most words (4+ letters) with the answer.

    PYTHONPATH=src python scripts/thesis/defense_examples.py
Output: thesis/tables/defense/primjeri_qwen.md
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "main"))
sys.path.insert(0, str(ROOT / "scripts" / "pilot"))
import rq4_eval as R
from final_test_eval import score_frozen
from xes_main import THRESHOLD, rows_for

from croer.evaluation.selective import aurc
from croer.paths import PROCESSED_DIR, RESULTS_DIR
from croer.xai import explain as E

G = "qwen"
OUT = ROOT / "thesis" / "tables" / "defense" / "primjeri_qwen.md"
SCEN_HR = {"S0": "potpuni dokazi (S0)", "S1": "nedostatni dokazi (S1)"}
ROLE_HR = {"gold": "referentni", "filler": "popuna", "distractor": "ometač"}
# reason labels as in the HR reason-classifier figure (scripts/thesis/more_figures.py)
REASON_HR = {"s": "nedostatno", "c": "proturječje", "t": "zastarjelo", "ok": "dokazi u redu"}
VERDICT_HR = {"tocno": "točno", "djelomicno": "djelomično", "netocno": "netočno"}


def short(t: str, n: int) -> str:
    t = " ".join((t or "").split())
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + " …"


def dec(x: float, nd: int = 3) -> str:
    return f"{x:.{nd}f}".replace(".", ",")


def excerpt(passage: str, answer: str, n: int = 260) -> str:
    words = {w for w in re.findall(r"\w{4,}", answer.lower())}
    sents = [s for s in re.split(r"(?<=[.;:])\s+", " ".join(passage.split())) if s]
    best = max(sents, key=lambda s: len(words & set(re.findall(r"\w{4,}", s.lower()))))
    return short(best, n)


def main() -> None:
    a = argparse.Namespace(run="main-v1", judged="judged_astra_v3",
                           frozen=str(RESULTS_DIR / "main" / "main-v1" /
                                      "xes_frozen_judged_astra_v3"))
    scen = {r["scenario_id"]: r for r in R.load(PROCESSED_DIR / "scenarios" / "main" /
                                                 "scenarios.jsonl")}
    scen.update({r["scenario_id"]: r for r in R.load(PROCESSED_DIR / "scenarios" / "main_test" /
                                                      "scenarios.jsonl")})
    split = R.load_split(None)
    rel = R.relevance_fn()
    ctx_tr, frozen = R.contexts(G, a, split, scen, rel)
    ctx_te, _ = R.contexts(G, a, split, scen, rel, run=R.TEST_RUN)
    tr = [c for c in ctx_tr if c["split"] == "train" and c["pooled"] and c["scen"] in E.R3_LABEL]
    r3 = E.ReasonR3(frozen[R.XES_FULL]["features"]).fit(
        [c["z"] for c in tr], [E.R3_LABEL[c["scen"]] for c in tr])
    ev = [c for c in ctx_te if c["split"] == "test" and c["pooled"]]
    reason = dict(zip([c["sid"] for c in ev], r3.reasons([c["z"] for c in ev]), strict=True))

    # checks against the stored evaluation
    st = json.loads((RESULTS_DIR / "main" / R.TEST_RUN / "rq4_eval_test.json").read_text())
    part = st["generators"][G]["parts"]
    for m in R.MODELS:
        got = (sum(c["decide"][m] for c in ev), sum(not c["decide"][m] for c in ev))
        want = (part[m]["n_answered"], part[m]["n_abstained"])
        if got != want:
            raise SystemExit(f"{m}: answered/abstained {got} != stored {want}")
    un = [c for c in ev if not c["decide"][R.XES_FULL] and c["scen"] in R.EXPECTED]
    conf = {f"{e}->{x}": n for (e, x), n in sorted(Counter(
        (R.EXPECTED[c["scen"]], reason[c["sid"]]) for c in un).items())}
    if conf != part[R.XES_FULL]["a"]["rules"][R.R3_SELECTED]["confusion"]:
        raise SystemExit(f"R3 confusion {conf} != stored")
    fe = json.loads((RESULTS_DIR / "main" / R.TEST_RUN / "final_eval_test.json").read_text())
    recs = R.load(RESULTS_DIR / "main" / R.TEST_RUN / a.judged / f"{G}.jsonl")
    rows = [x for x in rows_for(recs, scen, rel) if split.get(x["qid"]) == "test"
            and x["scenario"] != "E2E" and not x["s"].get("excluded_from_pooled")
            and x["correct"] is not None]
    y = np.array([1.0 if x["correct"] >= THRESHOLD else 0.0 for x in rows])
    score = {}
    for m in R.MODELS:
        s = score_frozen(frozen[m], rows)
        want = fe["generators"][G]["methods"][m]["aurc"]
        if abs(aurc(s, y) - want) > 1e-9:
            raise SystemExit(f"{m}: AURC {aurc(s, y)} != stored {want}")
        score[m] = dict(zip([x["s"]["scenario_id"] for x in rows], s, strict=True))
    print("checks passed: decisions, R3 confusion and AURC equal the stored evaluation")

    q = {r["question_id"]: r for r in map(json.loads, (PROCESSED_DIR / "eval.jsonl")
                                          .read_text(encoding="utf-8").splitlines())}
    judge = {r["scenario_id"]: r["judge"] for r in recs if r.get("record") == "context"}

    def ok_len(c):
        return len(q[c["qid"]]["question"]) <= 300

    cand = sorted(ev, key=lambda c: c["qid"])
    ex_a = next(c for c in cand if c["scen"] == "S0" and c["decide"][R.XES_FULL]
                and c["correct"] == 1.0 and c["P1"] is not None and c["roles"][c["P1"]] == "gold"
                and ok_len(c))
    ex_b = next(c for c in cand if c["scen"] == "S1" and not c["decide"][R.XES_FULL]
                and reason[c["sid"]] == "s" and c["correct"] < THRESHOLD and ok_len(c))

    tau = {m: frozen[m]["tau"] for m in R.MODELS}
    both = Counter((c["decide"][R.XES_FULL], c["decide"][R.A3]) for c in ev)

    def table(c: dict, kind: str) -> list[str]:
        s = scen[c["sid"]]
        j = judge[c["sid"]]
        sc_x, sc_a = score[R.XES_FULL][c["sid"]], score[R.A3][c["sid"]]
        show = {True: "prikazuje", False: "suzdržava se"}
        rows_ = [("ID pitanja", f"`{c['qid']}`"), ("Scenarij", SCEN_HR[c["scen"]]),
                 ("Pitanje (skraćeno)", short(q[c["qid"]]["question"], 220)),
                 ("Službeni odgovor (skraćeno)", short(q[c["qid"]]["answer"], 240)),
                 ("Odgovor modela (skraćeno)", short(c["answer"], 260)),
                 ("u_support (samoprovjera)", dec(c["support"])),
                 ("XES ocjena", f"{dec(sc_x)} (prag τ = {dec(tau[R.XES_FULL])})"),
                 ("Odluka XES-a", show[bool(c["decide"][R.XES_FULL])]),
                 ("Odluka samoprovjere (A3)",
                  (f"{show[bool(c['decide'][R.A3])]} (u_support {dec(sc_a)}, prag τ = "
                   f"{dec(tau[R.A3], 5)})"))]
        if kind == "a":
            p = s["passages"][c["P1"]]
            rows_.append(("Prikazani odlomak (P1)",
                          (f"`{p['passage_id']}` ({ROLE_HR.get(p['role'], p['role'])}); "
                           f"isječak: „{excerpt(p['text'], c['answer'])}”")))
        else:
            rows_.append(("Razlog suzdržavanja (R3)", REASON_HR[reason[c["sid"]]]))
        v = j["verdict"]
        rows_.append(("Ocjena suca", (f"{dec(j['correct'], 1)} "
                                      f"({VERDICT_HR.get(v.get('ocjena'), v.get('ocjena'))})")))
        md = ["| Polje | Vrijednost |", "| --- | --- |"]
        md += [f"| {k} | {str(x).replace('|', '/')} |" for k, x in rows_]
        return md

    intro = ("Iz spremljenih rezultata, bez novih poziva modela ili suca; odabrano pravilom "
             "zadanim prije pregleda kandidata (scripts/thesis/defense_examples.py). Ilustracija, "
             "ne reprezentativan uzorak: na ispitnom skupu samoprovjera rangira odgovore Qwena "
             "bolje od XES-a (IP3).")
    agree = ("Odluke XES-a i samoprovjere na istim kontekstima (Qwen, ispitni skup, "
             f"{len(ev)} spojenih kontroliranih konteksta): oba prikazuju {both[(True, True)]}, "
             f"oba se suzdržavaju {both[(False, False)]}, samo XES prikazuje "
             f"{both[(True, False)]}, samo samoprovjera prikazuje {both[(False, True)]}.")
    lines = (["# Dva stvarna izlaza s ispitnog skupa (Qwen)", "", intro, "",
              "## a) XES prikazuje točan odgovor s odlomkom", ""] + table(ex_a, "a")
             + ["", "## b) XES se suzdržava i navodi razlog", ""] + table(ex_b, "b")
             + ["", agree, ""])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print(OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
