"""GPU worker of the simulator (inside scripts/supek/simulator_worker.pbs): loads one generator
once and answers queued simulator requests with the pilot generation code
(croer.generation.runner.run_model: answer, sufficiency over all subsets, contradiction, support,
answer log-probs; every call cached). Stops when idle, on a stop file, or at walltime.

    python -m croer.simulator.worker --model qwen
"""

from __future__ import annotations

import argparse
import json
import os
import time
import traceback

import yaml

from croer.generation.runner import Backend, run_model
from croer.paths import CONFIGS_DIR, EVAL_PATH
from croer.simulator.core import OUT, QUEUE, WORKERS, _write

IDLE_MINUTES = 30


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    a = ap.parse_args()
    state = WORKERS / f"{a.model}.json"
    stop = WORKERS / f"{a.model}.stop"
    stop.unlink(missing_ok=True)
    job = os.environ.get("PBS_JOBID", "")
    base = {"model": a.model, "job_id": job}
    _write(state, {**base, "state": "starting", "ts": time.strftime("%Y-%m-%dT%H:%M:%S")})
    cfg = yaml.safe_load((CONFIGS_DIR / "models.yaml").read_text())
    questions = {json.loads(x)["question_id"]: json.loads(x)
                 for x in EVAL_PATH.read_text(encoding="utf-8").splitlines()}
    be = Backend(a.model, cfg)
    last = time.time()
    _write(state, {**base, "state": "ready", "ts": time.strftime("%Y-%m-%dT%H:%M:%S")})
    while not stop.exists() and time.time() - last < IDLE_MINUTES * 60:
        reqs = sorted((QUEUE / a.model).glob("*.json"))
        if not reqs:
            time.sleep(2)
            continue
        path = reqs[0]
        req = json.loads(path.read_text(encoding="utf-8"))
        out = OUT / req["id"]
        _write(out / "request.json", req)
        path.unlink()
        _write(state, {**base, "state": "busy", "request": req["id"],
                       "ts": time.strftime("%Y-%m-%dT%H:%M:%S")})
        t0 = time.time()
        try:
            scen = {"question_id": req["question_id"], "as_of_date": req["as_of_date"],
                    "scenario": "SIM", "scenario_id": f"{req['question_id']}|SIM-{req['id']}",
                    "status": "ok", "label": None, "expected": None, "natural": None,
                    "synthetic": any(p.get("synthetic") for p in req["passages"]),
                    "gold_source": None, "passages": req["passages"]}
            run_model(be, [scen], questions, out, f"simulator/{req['id']}",
                      req["prompt_version"], req["max_tokens"])
            _write(out / "done.json", {"seconds": round(time.time() - t0, 1),
                                       "new_calls": be.n_calls})
        except Exception as e:  # noqa: BLE001 - reported to the app, the worker goes on
            _write(out / "error.json", {"error": repr(e), "trace": traceback.format_exc()})
        last = time.time()
        _write(state, {**base, "state": "ready", "ts": time.strftime("%Y-%m-%dT%H:%M:%S")})
    _write(state, {**base, "state": "stopped", "ts": time.strftime("%Y-%m-%dT%H:%M:%S")})


if __name__ == "__main__":
    main()
