"""Result of the manual check of EuroLLM no-retrieval (B0) answers that the judge marked correct.

Reads data/annotations/b0_check_<generator>.csv after Marija has filled in
`check_correct` (da / djelomicno / ne) and `check_how_known` (opce / specificno / ne znam).
Reports, with 95 % Wilson intervals:
- the share of judged-correct answers that are correct on reading (strict: "da"; lenient: "da" or
  "djelomicno", which matches the judge's rule that a partial rating counts as correct);
- how the correct ones could be known without retrieval: general knowledge ("opce", e.g. that VAT
  is not an eligible cost) or call-specific facts ("specificno");
- an estimate of the B0 correct rate after the check: the judged rate times the strict / lenient
  share (the judged rate's own sampling error is ignored; stated as an approximation).
Changes nothing in the CSV or in any result.

    PYTHONPATH=src python scripts/main/b0_check_analysis.py [--generator eurollm]
Output: results/main/main-v1/b0_check_<generator>.{json,md}
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import unicodedata
from collections import Counter
from pathlib import Path

from croer.paths import ANNOTATIONS_DIR, RESULTS_DIR
from croer.provenance import git_hash

COL_OK = "check_correct (da/djelomicno/ne)"
COL_HOW = "check_how_known (opce/specificno/ne znam)"
OK = {"da", "djelomicno", "ne"}
HOW = {"opce", "specificno", "ne znam"}


def norm(x: str | None) -> str:
    x = unicodedata.normalize("NFKD", (x or "").strip().lower())
    return "".join(c for c in x if not unicodedata.combining(c)).replace("đ", "d")


def wilson(k: int, n: int, z: float = 1.96) -> list[float]:
    if not n:
        return [float("nan")] * 2
    p, d = k / n, 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return [c - h, c + h]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--generator", default="eurollm")
    ap.add_argument("--csv", type=Path, help="default data/annotations/b0_check_<generator>.csv")
    ap.add_argument("--out", type=Path, help="output stem (default in results/main/main-v1/)")
    a = ap.parse_args()
    path = a.csv or ANNOTATIONS_DIR / f"b0_check_{a.generator}.csv"
    meta = json.loads(path.with_suffix(".meta.json").read_text(encoding="utf-8"))
    rows = list(csv.DictReader(path.open(encoding="utf-8-sig"), delimiter=";"))
    ok = [norm(r[COL_OK]) for r in rows]
    how = [norm(r[COL_HOW]) for r in rows]
    bad = [(r["no"], o) for r, o in zip(rows, ok, strict=True) if o not in OK]
    if bad:
        sys.exit(f"rows without a valid check_correct value (da/djelomicno/ne): {bad}")
    bad_how = [(r["no"], h) for r, h, o in zip(rows, how, ok, strict=True)
               if o != "ne" and h not in HOW]
    if bad_how:
        print(f"warning: correct rows without check_how_known: {bad_how}", file=sys.stderr)
    n = len(rows)
    c = Counter(ok)
    strict, lenient = c["da"], c["da"] + c["djelomicno"]
    # judged B0 correct rate from the RQ1 table (pool = judged-correct validation answers)
    rq1 = json.loads((RESULTS_DIR / "main" / "main-v1" / "rq1_descriptive.json")
                     .read_text(encoding="utf-8"))
    judged_rate = rq1["generators"][a.generator]["validation"]["B0"]["correct"]["mean"]
    res = {
        "generator": a.generator, "n": n, "pool": meta["pool"], "counts": dict(c),
        "strict": {"k": strict, "value": strict / n, "ci": wilson(strict, n)},
        "lenient": {"k": lenient, "value": lenient / n, "ci": wilson(lenient, n)},
        "how_known_among_lenient": dict(Counter(h for h, o in zip(how, ok, strict=True)
                                                if o != "ne")),
        "judged_b0_rate": judged_rate,
        "git_hash": git_hash(), "sample_git_hash": meta["git_hash"],
    }
    for k in ("strict", "lenient"):
        res[k]["b0_rate_estimate"] = [judged_rate * x for x in
                                          (res[k]["value"], *res[k]["ci"])]
    out = a.out or RESULTS_DIR / "main" / "main-v1" / f"b0_check_{a.generator}"
    out.with_suffix(".json").write_text(json.dumps(res, ensure_ascii=False, indent=1),
                                        encoding="utf-8")
    f = lambda m: f"{m['k']}/{n} = {m['value']:.3f} [{m['ci'][0]:.3f}, {m['ci'][1]:.3f}]"
    md = [f"# Manual check of {a.generator} B0 answers judged correct ({n} of {meta['pool']})", "",
          f"counts: {dict(c)}", "",
          f"- correct on reading (strict, 'da'): {f(res['strict'])}",
          f"- correct or partly correct (lenient, judge's rule): {f(res['lenient'])}",
          f"- how known (correct or partly correct): {res['how_known_among_lenient']}"]
    for k in ("strict", "lenient"):
        e = res[k]["b0_rate_estimate"]
        md.append(f"- B0 correct rate after the check ({k}, approx.): {e[0]:.3f} "
                  f"[{e[1]:.3f}, {e[2]:.3f}] (judged {judged_rate:.3f})")
    out.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
