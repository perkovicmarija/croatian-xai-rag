"""Judge the generated pilot answers (login node, container Python; network). Default judge:
gpt-6.2-astra, reasoning medium (decision 8 Dec 2026); earlier runs used gpt-6-luna.
Abstained answers (by the generator's own flag) are not judged for correctness.
`judge.correct` is completeness against the corpus-supported key facts (decision 8 Dec 2026);
`correct_judge` is the judge's overall score against all facts; `out_of_corpus` tracks the
unsupported / contradicted facts.

    apptainer exec -B /lustre --env PYTHONPATH=$PWD/src $SIF python3 scripts/pilot/judge_answers.py --run dryrun
Output: results/pilot/<run>/judged/<model>.jsonl (records + "judge" field).
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor

from croer.azure import AzureChat, message_text
from croer.azure.core import RetryPolicy
from croer.evaluation import judge as J
from croer.generation.parsing import parse_answer
from croer.paths import ANNOTATIONS_DIR, EVAL_PATH, RESULTS_DIR

WORKERS = 2


def parse_json(text: str):
    import re
    t = re.sub(r"^```(json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    for cand in (t, (re.search(r"\{.*\}", t, re.DOTALL) or [None])[0]):
        if cand:
            try:
                return json.loads(cand)
            except json.JSONDecodeError:
                pass
    return None


def key_facts() -> tuple[dict[str, list[dict]], str]:
    rev = ANNOTATIONS_DIR / "pilot_evidence.jsonl"
    path, src = (rev, "reviewed") if rev.exists() else (
        ANNOTATIONS_DIR / "pilot_evidence_draft.jsonl", "draft")
    return {json.loads(x)["question_id"]: json.loads(x)["key_facts"]
            for x in path.read_text(encoding="utf-8").splitlines()}, src


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--out", default="judged", help="output folder under the run (e.g. judged_v2)")
    ap.add_argument("--judge", default="judge_astra",
                    choices=["judge", "judge_sol", "judge_astra"],
                    help="deployment role in configs/azure.yaml; default gpt-6.2-astra (Marija, "
                         "8 Dec 2026); judge = gpt-6-luna")
    ap.add_argument("--reasoning", default=None, choices=["low", "medium", "high"],
                    help="reasoning effort for judges that cannot turn it off (Sol, Astra)")
    ap.add_argument("--prompt", default="v2", choices=["v2", "v3"],
                    help="judge prompt: answer-judge-v2 (of record so far) or answer-judge-v3")
    ap.add_argument("--only-sample", action="store_true",
                    help="judge only the items of the judge-check sample")
    ap.add_argument("--sample-key", default="judge_check_key.jsonl",
                    help="key file of the sample under data/annotations (round 3: "
                         "judge_check3_key.jsonl)")
    a = ap.parse_args()
    base = RESULTS_DIR / "pilot" / a.run
    qs = {json.loads(x)["question_id"]: json.loads(x)
          for x in EVAL_PATH.read_text(encoding="utf-8").splitlines()}
    facts, fact_src = key_facts()
    chat = AzureChat(deployment=a.judge)
    params = dict(J.PARAMS)
    if a.judge != "judge":  # Sol/Astra: no temperature 0, reasoning always on
        params.pop("temperature", None)
        params["reasoning_effort"] = a.reasoning or "medium"
        params["max_completion_tokens"] = 6000  # room for reasoning tokens
    sample = None
    if a.only_sample:
        sample = {(k["model"], k["scenario_id"]) for k in map(json.loads, (
            ANNOTATIONS_DIR / a.sample_key).read_text(encoding="utf-8")
            .splitlines()) if k["run"] == a.run}
    chat.policy = RetryPolicy(max_attempts=10, base_delay=5.0, max_delay=120.0)
    (base / a.out).mkdir(exist_ok=True)
    for path in sorted(base.glob("*.jsonl")):
        recs = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
        for r in recs:  # re-derive with the current parser (abstention rule of 19 Nov)
            r.update(parse_answer(r["raw"].get("text", "")))
        # pilot-v2 ("always answer"): every answer is judged, abstention is XES's decision;
        # pilot-v1: answers the generator abstained on are not judged
        todo = [r for r in recs if r.get("answer")
                and (not r["abstain"] or r.get("prompt_version") == "pilot-v2")
                and (sample is None or (path.stem, r["scenario_id"]) in sample)]

        def ask(r):
            q = qs[r["question_id"]]
            build = J.judge_messages_v3 if a.prompt == "v3" else J.judge_messages
            rec = chat.complete(build(q, facts.get(r["question_id"], []),
                                                 r["answer"]), **params)
            return parse_json(message_text(rec)), rec["key"]

        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            res = dict(zip([r["scenario_id"] for r in todo], pool.map(ask, todo)))
        for r in recs:
            f = facts.get(r["question_id"], [])
            v, key = res.get(r["scenario_id"], (None, None))
            cs = J.corpus_scores(v, f)
            r["judge"] = {"verdict": v, "cache_key": key,
                          # primary target: completeness against corpus-supported facts
                          "correct": cs["correct_corpus"], "correct_judge": J.correctness(v),
                          "correct_facts_only": cs["correct_facts_only"],
                          "out_of_corpus": cs["out_of_corpus"],
                          "wrong_claims": (len(v.get("krive_tvrdnje") or [])
                                           if v and "krive_tvrdnje" in v else None),
                          "numeric_fact_match": J.numeric_fact_match(f, r.get("answer", "")),
                          "key_facts_source": fact_src, "model": chat.dep_cfg["model"],
                          "model_version": chat.dep_cfg["model_version"],
                          "prompt_version": (J.PROMPT_VERSION_V3 if a.prompt == "v3"
                                             else J.PROMPT_VERSION), "params": params,
                          "judged": r["scenario_id"] in res}
        (base / a.out / path.name).write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs), encoding="utf-8")
        print(path.name, len(todo), "judged", chat.stats)


if __name__ == "__main__":
    main()
