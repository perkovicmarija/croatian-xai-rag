"""Download the six external legal acts that enter the corpus (docs/decisions.md, 17 Nov 2026).

EU: consolidated texts in Croatian from EUR-Lex (HTML). HR: every act of the amendment chain
from Narodne novine (full-text HTML), each as a separate dated document. Only versions in force
at some point between 01.04.2022 and 30.06.2025 (and the base texts they amend); NN 155/2025
and NN 106/2026 are out of scope.

Polite: one request at a time, PAUSE_S seconds between requests, a generic User-Agent, TLS
verified with the Mozilla CA bundle (the login node's system store lacks the Sectigo R46 root
used by narodne-novine.nn.hr). Existing files are never overwritten.

Validity dates come from EUR-Lex (consolidated versions) and from the final article of each
NN act (entry into force; "osmoga dana od dana objave" = publication + 8 days). Convention:
``valid_to`` is the first day the text is no longer valid (empty = still in force on
30.06.2025). Run (login node, CPU, ~3 minutes):

    module load utils/python/3.12.2   # provides libssl for the venv Python
    /lustre/scratch/mperkovi2/venvs/dev/bin/python scripts/data/download_legal.py
    /lustre/scratch/mperkovi2/venvs/dev/bin/python scripts/data/download_legal.py --manifest
"""

from __future__ import annotations

import ssl
import sys
import time
import urllib.request
from pathlib import Path

RAW = Path(__file__).resolve().parents[2] / "data" / "raw" / "legal"
PAUSE_S = 6
USER_AGENT = "Mozilla/5.0 (compatible; research-downloader/1.0)"
EURLEX = "https://eur-lex.europa.eu/legal-content/HR/TXT/HTML/?uri=CELEX:{}"
NN = "https://narodne-novine.nn.hr/clanci/sluzbeni/full/{}.html"

# (path under data/raw/legal, url, act, doc_type, version, valid_from, valid_to, notes)
EU = [
    (
        "eu/651_2014_GBER/02014R0651-20210801.html",
        "02014R0651-20210801",
        "2021-08-01",
        "2023-05-25",
        "last amended by 2021/1237",
    ),
    (
        "eu/651_2014_GBER/02014R0651-20230525.html",
        "02014R0651-20230525",
        "2023-05-25",
        "2023-07-01",
        "last amended by 2023/917",
    ),
    (
        "eu/651_2014_GBER/02014R0651-20230701.html",
        "02014R0651-20230701",
        "2023-07-01",
        "",
        "last amended by 2023/1315 (validity extended to 31.12.2026)",
    ),
    (
        "eu/1407_2013_de_minimis/02013R1407-20200727.html",
        "02013R1407-20200727",
        "2020-07-27",
        "2023-10-25",
        "amended by 2020/972 (validity extended to 31.12.2023)",
    ),
    (
        "eu/1407_2013_de_minimis/02013R1407-20231025.html",
        "02013R1407-20231025",
        "2023-10-25",
        "2024-01-01",
        "amended by 2023/2391; regulation expired 31.12.2023, replaced by 2023/2831",
    ),
    (
        "eu/2023_2831_de_minimis/32023R2831.html",
        "32023R2831",
        "2024-01-01",
        "",
        (
            "original act (never amended; the Croatian consolidated version 02023R2831-20231215 is not "
            "on EUR-Lex: HTTP 404); entry into force 01.01.2024, applies until 31.12.2030 (Art. 8)"
        ),
    ),
]
# Croatian-language corrigenda not incorporated in every consolidated version. GBER has three
# HR corrigenda, R(08), R(10), R(16) = C1, C2, C5 in the consolidated texts; C1 and C2 are in
# all three versions, C5 (SL L 132, 17.5.2023) only in 2023-05-25 and 2023-07-01.
CORRIGENDA = [
    (
        "eu/651_2014_GBER/32014R0651R(16).html",
        "32014R0651R(16)",
        "2023-05-17",
        "",
        (
            "corrigendum C5 (SL L 132, 17.5.2023), HR version: Art. 17(4) 'jedan od sljedećih uvjeta' -> "
            "'sve sljedeće uvjete'; corrects the text ab initio; incorporated in 02014R0651-20230525 and "
            "-20230701, not in -20210801"
        ),
    ),
]
EU_ACTS = {
    "651_2014": "EU 651/2014 (GBER)",
    "1407_2013": "EU 1407/2013 (de minimis)",
    "2023_2831": "EU 2023/2831 (de minimis)",
}

ZOG = "Zakon o gradnji"
PJG = "Pravilnik o jednostavnim i drugim građevinama i radovima"
PSP = "Pravilnik o sustavu za praćenje, mjerenje i verifikaciju ušteda energije"
PEP = "Pravilnik o energetskom pregledu za velika poduzeća"
# (slug, NN page id, act, doc_type, NN number, published, valid_from, notes)
HR = [
    (
        "zakon_o_gradnji",
        "2013_12_153_3221",
        ZOG,
        "hr_act_base",
        "NN 153/2013",
        "2013-12-18",
        "2014-01-01",
        "in force 01.01.2014 (Art. 203; some provisions later)",
    ),
    (
        "zakon_o_gradnji",
        "2017_03_20_456",
        ZOG,
        "hr_act_amendment",
        "NN 20/2017",
        "2017-03-08",
        "2017-03-09",
        "first day after publication (Art. 67)",
    ),
    (
        "zakon_o_gradnji",
        "2019_04_39_802",
        ZOG,
        "hr_act_amendment",
        "NN 39/2019",
        "2019-04-17",
        "2019-04-25",
        "eighth day after publication (Art. 66)",
    ),
    (
        "zakon_o_gradnji",
        "2019_12_125_2489",
        ZOG,
        "hr_act_amendment",
        "NN 125/2019",
        "2019-12-20",
        "2019-12-28",
        (
            "eighth day after publication (Art. 43); some provisions from 10.03.2020, "
            "31.12.2020 and 01.01.2025"
        ),
    ),
    (
        "zakon_o_gradnji",
        "2024_12_145_2374",
        ZOG,
        "hr_act_amendment",
        "NN 145/2024",
        "2024-12-13",
        "2025-01-01",
        "in force 01.01.2025 (Art. 71); Art. 62 from 01.01.2026",
    ),
    (
        "pravilnik_jednostavne_gradevine",
        "2017_11_112_2625",
        PJG,
        "hr_act_base",
        "NN 112/2017",
        "2017-11-17",
        "2017-11-25",
        "eighth day after publication (Art. 10); repeals NN 79/14, 41/15, 75/15",
    ),
    (
        "pravilnik_jednostavne_gradevine",
        "2018_04_34_656",
        PJG,
        "hr_act_amendment",
        "NN 34/2018",
        "2018-04-11",
        "2018-04-19",
        "eighth day after publication (Art. 5)",
    ),
    (
        "pravilnik_jednostavne_gradevine",
        "2019_04_36_755",
        PJG,
        "hr_act_amendment",
        "NN 36/2019",
        "2019-04-10",
        "2019-04-18",
        "eighth day after publication (Art. 7)",
    ),
    (
        "pravilnik_jednostavne_gradevine",
        "2019_10_98_1985",
        PJG,
        "hr_act_amendment",
        "NN 98/2019",
        "2019-10-16",
        "2019-10-24",
        "eighth day after publication (Art. 5)",
    ),
    (
        "pravilnik_jednostavne_gradevine",
        "2020_03_31_677",
        PJG,
        "hr_act_amendment",
        "NN 31/2020",
        "2020-03-18",
        "2020-03-26",
        "eighth day after publication (Art. 5); Art. 4(1) applies from 24.10.2019",
    ),
    (
        "pravilnik_jednostavne_gradevine",
        "2022_06_74_1094",
        PJG,
        "hr_act_amendment",
        "NN 74/2022",
        "2022-06-29",
        "2022-06-30",
        "first day after publication (Art. 7)",
    ),
    (
        "pravilnik_jednostavne_gradevine",
        "2023_12_155_2378",
        PJG,
        "hr_act_amendment",
        "NN 155/2023",
        "2023-12-22",
        "2023-12-30",
        "eighth day after publication (Art. 8)",
    ),
    (
        "pravilnik_pracenje_usteda",
        "2021_09_98_1772",
        PSP,
        "hr_act_base",
        "NN 98/2021",
        "2021-09-08",
        "2021-09-16",
        "eighth day after publication (Art. 22); repeals NN 33/20",
    ),
    (
        "pravilnik_pracenje_usteda",
        "2022_03_30_370",
        PSP,
        "hr_act_amendment",
        "NN 30/2022",
        "2022-03-09",
        "2022-03-17",
        "eighth day after publication (Art. 2)",
    ),
    (
        "pravilnik_pracenje_usteda",
        "2023_08_96_1432",
        PSP,
        "hr_act_amendment",
        "NN 96/2023",
        "2023-08-23",
        "2023-08-31",
        "eighth day after publication (Art. 3)",
    ),
    (
        "pravilnik_energetski_pregled",
        "2015_11_123_2340",
        PEP,
        "hr_act_base",
        "NN 123/2015",
        "2015-11-11",
        "2015-11-12",
        "first day after publication (Art. 36)",
    ),
    (
        "pravilnik_energetski_pregled",
        "2020_01_5_63",
        PEP,
        "hr_act_amendment",
        "NN 5/2020",
        "2020-01-15",
        "2020-01-23",
        "eighth day after publication (Art. 5)",
    ),
    (
        "pravilnik_energetski_pregled",
        "2021_09_97_1761",
        PEP,
        "hr_act_amendment",
        "NN 97/2021",
        "2021-09-03",
        "2021-09-11",
        "eighth day after publication (Art. 10)",
    ),
]


def ssl_context() -> ssl.SSLContext:
    try:
        import certifi  # type: ignore

        cafile = certifi.where()
    except ImportError:
        from pip._vendor import certifi  # type: ignore

        cafile = certifi.where()
    return ssl.create_default_context(cafile=cafile)


def fetch(url: str, dest: Path, ctx: ssl.SSLContext) -> str:
    if dest.exists():
        return "exists"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, context=ctx, timeout=120) as r:
        if r.status != 200:
            raise RuntimeError(f"{url}: HTTP {r.status}")
        data = r.read()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return f"{len(data)} bytes"


def targets() -> list[tuple[Path, str]]:
    out = [(RAW / path, EURLEX.format(celex)) for path, celex, *_ in EU + CORRIGENDA]
    out += [(RAW / "hr" / slug / f"{page}.html", NN.format(page)) for slug, page, *_ in HR]
    return out


def manifest_rows() -> dict[str, dict[str, str]]:
    """Provenance metadata for data/raw_manifest.tsv, keyed by path under data/raw/."""
    rows: dict[str, dict[str, str]] = {}
    common = {"retrieved_at": "2026-11-17", "acquisition": "scripted_download"}
    for path, celex, vf, vt, notes in EU + CORRIGENDA:
        act = EU_ACTS["_".join(path.split("/")[1].split("_")[:2])]
        corr = "R(" in celex
        rows[f"legal/{path}"] = common | {
            "call": act,
            "doc_type": "eu_corrigendum"
            if corr
            else ("eu_act" if celex.startswith("3") else "eu_consolidated"),
            "version": celex,
            "valid_from": vf,
            "valid_to": vt,
            "source_page": EURLEX.format(celex),
            "notes": notes
            + (
                ""
                if corr
                else "; EUR-Lex consolidated texts are documentation, not authentic"
                if celex.startswith("0")
                else ""
            ),
        }
    for slug, page, act, doc_type, nn, published, vf, notes in HR:
        rows[f"legal/hr/{slug}/{page}.html"] = common | {
            "call": act,
            "doc_type": doc_type,
            "version": nn,
            "valid_from": vf,
            "valid_to": "",
            "source_page": NN.format(page),
            "notes": f"published {published}; {notes}; empty valid_to = act still in force on 30.06.2025",
        }
    return rows


def write_manifest() -> None:
    """Refresh data/raw_manifest.tsv and fill the metadata of the legal files."""
    sys.path.insert(0, str(RAW.parents[2] / "src"))
    from croer.data.manifest import ManifestEntry, read_manifest, refresh, scan, write_manifest

    meta = manifest_rows()
    entries = refresh(scan(), read_manifest())
    missing = sorted(set(meta) - {e.path for e in entries})
    if missing:
        raise SystemExit(f"not downloaded: {missing}")
    write_manifest(
        [ManifestEntry(e.path, e.size_bytes, e.sha256, meta.get(e.path, e.meta)) for e in entries]
    )
    print(f"manifest: {len(meta)} legal rows")


def main() -> int:
    if "--manifest" in sys.argv:
        write_manifest()
        return 0
    ctx = ssl_context()
    todo = targets()
    for n, (dest, url) in enumerate(todo, 1):
        status = fetch(url, dest, ctx)
        print(f"[{n}/{len(todo)}] {dest.relative_to(RAW)}: {status}", flush=True)
        if status != "exists" and n < len(todo):
            time.sleep(PAUSE_S)
    return 0


if __name__ == "__main__":
    sys.exit(main())
