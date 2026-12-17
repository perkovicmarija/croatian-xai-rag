"""Contexts for RQ4 (are explanations faithful and stable under bad evidence?), controlled
scenarios S0-S5 (docs/plan.md, RQ4). Validation by default; the test split only with
`--split test --allow-test`, which requires the committed RQ4 pre-registration lock
(configs/rq4_preregistration.sha256; docs/decisions.md "PRE-REGISTRATION: RQ4 explanations").

For every validation context of one generator in the main run, four variants:
* `~del_top`  - the passage with the largest Shapley value (phi over the sufficiency function,
  croer.decision.features.shapley) removed (faithfulness, deletion test);
* `~del_rand` - one other passage removed, chosen at random (seed 42 + scenario id): the control;
* `~perm1`, `~perm2` - the same passages in two random orders (stability of phi and of the
  decision under order permutation).
* `~del_loo` (option `--loo`, separate output directory) - the passage whose removal lowers the
  log-probability of the original answer the most (P2 in croer.xai.explain), only where it
  differs from the top-phi passage (otherwise `~del_top` already deletes it).
The deletion variants depend on the generator (its own phi), so there is one file per generator.
The variants are then run through the same generation pipeline (croer.generation.runner), so
every XES signal is recomputed on them; nothing is judged (the decision change needs no label).

    PYTHONPATH=src python scripts/main/rq4_scenarios.py --model qwen
Output: data/processed/scenarios/main_rq4/<model>.jsonl (validation; `--loo`: main_rq4_loo/);
test: main_rq4_test/ and main_rq4_loo_test/, from run main-v1-test and scenarios main_test/.
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

import numpy as np

from croer.decision.features import shapley
from croer.paths import PROCESSED_DIR, RESULTS_DIR, SPLITS_DIR
from croer.prereg import RQ4_LOCK, RQ4_MARK, check_lock
from croer.xai.explain import passage_loo_answer, passage_phi

SEED = 42
CONTROLLED = ("S0", "S1", "S2", "S3", "S4", "S5")
N_PERM = 2


def phi_of(rec: dict) -> np.ndarray:
    k = len(rec["passage_ids"])
    f = {int(m): v for m, v in rec["f"].items()}
    return np.asarray(shapley(f, k), float)


def variants(s: dict, phi: np.ndarray) -> list[dict]:
    sid, ps = s["scenario_id"], s["passages"]
    k = len(ps)
    out = []
    if k >= 2 and np.isfinite(phi).all():
        top = int(np.argmax(phi))
        rng = random.Random(f"{SEED}|{sid}|del_rand")
        rnd = rng.choice([i for i in range(k) if i != top])
        for name, i in (("del_top", top), ("del_rand", rnd)):
            out.append({**s, "scenario_id": f"{sid}~{name}",
                        "passages": [p for j, p in enumerate(ps) if j != i],
                        "rq4": {"base": sid, "variant": name, "removed_index": i,
                                "removed": ps[i]["passage_id"], "removed_phi": float(phi[i]),
                                "phi_base": phi.round(6).tolist()}})
    for n in range(1, N_PERM + 1):
        order = list(range(k))
        rng = random.Random(f"{SEED}|{sid}|perm{n}")
        for _ in range(10):  # a permutation that differs from the original order
            rng.shuffle(order)
            if order != list(range(k)) or k < 2:
                break
        out.append({**s, "scenario_id": f"{sid}~perm{n}", "passages": [ps[j] for j in order],
                    "rq4": {"base": sid, "variant": f"perm{n}", "order": order,
                            "phi_base": phi.round(6).tolist()}})
    return out


def loo_variant(s: dict, rec: dict, phi: np.ndarray) -> list[dict]:
    """`~del_loo`: delete P2 (largest drop of the original answer's log-probability) where it
    differs from P1 (argmax phi); empty list otherwise."""
    ps = s["passages"]
    p2 = passage_loo_answer(rec.get("answer_logprob") or {}, len(ps))
    p1 = passage_phi(phi) if np.isfinite(phi).all() else None
    top = int(np.argmax(phi)) if np.isfinite(phi).all() else None
    if p2 is None or p2 == top or len(ps) < 2:
        return []
    return [{**s, "scenario_id": f"{s['scenario_id']}~del_loo",
             "passages": [p for j, p in enumerate(ps) if j != p2],
             "rq4": {"base": s["scenario_id"], "variant": "del_loo", "removed_index": p2,
                     "removed": ps[p2]["passage_id"], "p1": p1,
                     "phi_base": phi.round(6).tolist()}}]


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--split", default="validation", choices=["validation", "test"])
    ap.add_argument("--allow-test", action="store_true",
                    help="needed for --split test; refused without the committed RQ4 lock")
    ap.add_argument("--run", default=None, help="default main-v1 (validation), main-v1-test")
    ap.add_argument("--scenarios", default=None)
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--loo", action="store_true",
                    help="only `~del_loo` variants (P2 != P1), into scenarios/main_rq4_loo")
    a = ap.parse_args(argv)
    test = a.split == "test"
    if test:
        if not a.allow_test:
            raise SystemExit("--split test needs --allow-test")
        print("RQ4 lock ok:", check_lock(RQ4_MARK, RQ4_LOCK))
    a.run = a.run or ("main-v1-test" if test else "main-v1")
    a.scenarios = a.scenarios or str(PROCESSED_DIR / "scenarios" /
                                     ("main_test" if test else "main") / "scenarios.jsonl")
    if a.out_dir is None:
        a.out_dir = str(PROCESSED_DIR / "scenarios" / (("main_rq4_loo" if a.loo else "main_rq4")
                                                       + ("_test" if test else "")))
    sq = json.loads((SPLITS_DIR / "splits.json").read_text())["questions"]
    split = {k: (v if isinstance(v, str) else v.get("split")) for k, v in sq.items()}
    scen = {r["scenario_id"]: r for r in
            map(json.loads, Path(a.scenarios).read_text(encoding="utf-8").splitlines())}
    recs = [json.loads(x) for x in (RESULTS_DIR / "main" / a.run / f"{a.model}.jsonl")
            .read_text(encoding="utf-8").splitlines()]
    out = []
    for r in recs:
        if r["record"] != "context" or r["scenario"] not in CONTROLLED:
            continue
        if split.get(r["question_id"]) != a.split:
            continue
        s = scen[r["scenario_id"]]
        assert [p["passage_id"] for p in s["passages"]] == r["passage_ids"], r["scenario_id"]
        if a.loo:
            out += loo_variant(s, r, phi_of(r))
        else:
            out += variants(s, phi_of(r))
    d = Path(a.out_dir)
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{a.model}.jsonl").write_text(
        "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in out), encoding="utf-8")
    n = len({x["rq4"]["base"] for x in out})
    print(f"{a.model}: {n} {a.split} contexts, {len(out)} variants -> {d / (a.model + '.jsonl')}")


if __name__ == "__main__":
    main()
