"""Launcher: `python -m croer.review <draft.jsonl> [options]`.

Starts Streamlit bound to 127.0.0.1 only (the Supek login node is shared), on the first free port
from --port, with a random access token: the app only opens from the printed URL. The
configuration reaches the app through environment variables.
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import socket
import subprocess
import sys
from pathlib import Path

from croer.paths import ANNOTATIONS_DIR, CORPUS_PATH, EVAL_PATH, SPLITS_DIR
from croer.review.store import default_decisions_path

HOST = "127.0.0.1"


def free_port(start: int, tries: int = 50) -> int:
    for port in range(start, start + tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind((HOST, port))
                return port
            except OSError:
                continue
    raise SystemExit(f"no free port in {start}-{start + tries - 1}")


def parse(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(prog="python -m croer.review",
                                 description="Review key facts and gold evidence.")
    ap.add_argument("input", help="evidence draft JSONL (question_id, key_facts, candidates), "
                                  "or with --judge a judge-check sample")
    ap.add_argument("--judge", action="store_true",
                    help="blind manual check of the answer judge (croer.review.judge_app)")
    ap.add_argument("--round", type=int, default=1, choices=[1, 2, 3],
                    help="judge check round: 2 = second round of ratings, kept apart "
                         "(judge_check_ratings_v2.jsonl, proposals judge_check_proposals_v2.csv); "
                         "3 = independent sample judge_check3_sample.jsonl, no proposals, v3 "
                         "rules (judge_check_ratings_v3.jsonl)")
    ap.add_argument("--annotator", default="M.P.", help="initials stored as verified_by")
    ap.add_argument("--decisions", help="decisions JSONL (default: derived from the input name "
                                        "and annotator, in data/annotations/)")
    ap.add_argument("--eval", default=str(EVAL_PATH))
    ap.add_argument("--corpus", default=str(CORPUS_PATH))
    ap.add_argument("--notes", default=str(SPLITS_DIR / "pilot.json"),
                    help="JSON with a natural_cases map {question_id: note} (optional)")
    ap.add_argument("--port", type=int, default=8501, help="first port to try")
    ap.add_argument("--no-git", action="store_true",
                    help="do not commit and push the decisions file on 'Gotovo'")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    a = parse(argv)
    inp = Path(a.input).resolve()
    if not inp.exists():
        raise SystemExit(f"input not found: {inp}")
    if a.decisions:
        dec = Path(a.decisions).resolve()
    elif a.judge:
        slug = "" if a.annotator == "M.P." else "_" + "".join(
            c for c in a.annotator.lower() if c.isalnum())
        rnd = "" if a.round == 1 else f"_v{a.round}"
        dec = ANNOTATIONS_DIR / f"judge_check_ratings{rnd}{slug}.jsonl"
    else:
        dec = default_decisions_path(inp, a.annotator, ANNOTATIONS_DIR)
    use_git = not a.no_git
    if use_git and subprocess.run(["git", "check-ignore", "-q", str(dec)], check=False,
                                  cwd=dec.parent).returncode == 0:
        # annotations are private since the repository became public (14 Dec 2026): never
        # commit them; the decisions file is saved on disk only (back it up separately)
        use_git = False
        print(f"git: {dec.name} is ignored (private), saved on disk only, not committed")
    cfg = {"input": str(inp), "decisions": str(dec), "annotator": a.annotator,
           "eval": str(Path(a.eval).resolve()), "corpus": str(Path(a.corpus).resolve()),
           "notes": a.notes, "git": use_git}
    if a.judge:
        rnd = "" if a.round == 1 else f"_v{a.round}"
        cfg["proposals"] = ("" if a.round >= 3 else
                            str(ANNOTATIONS_DIR / f"judge_check_proposals{rnd}.csv"))
        cfg["round"] = a.round
    token = secrets.token_urlsafe(18)
    port = free_port(a.port)
    os.environ["CROER_REVIEW_CONFIG"] = json.dumps(cfg)
    os.environ["CROER_REVIEW_TOKEN"] = token
    os.environ.setdefault("STREAMLIT_BROWSER_GATHER_USAGE_STATS", "false")
    print(f"decisions -> {dec}")
    print(f"\n  Open:  http://{HOST}:{port}/?token={token}\n  Token: {token}\n"
          "  (opened without ?token=..., e.g. from the VS Code Ports tab, the app asks for the "
          "token)\n", flush=True)
    from streamlit.web import cli as stcli

    app = "judge_app.py" if a.judge else "app.py"
    sys.argv = ["streamlit", "run", str(Path(__file__).with_name(app)),
                "--server.address", HOST, "--server.port", str(port),
                "--server.headless", "true", "--browser.gatherUsageStats", "false",
                "--server.fileWatcherType", "none", "--server.runOnSave", "false",
                "--global.showWarningOnDirectExecution", "false"]
    sys.exit(stcli.main())


if __name__ == "__main__":
    main()
