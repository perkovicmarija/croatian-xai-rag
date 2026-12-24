"""Build paper/references.bib from verified metadata (never from memory).

Sources, cached in docs/literature/metadata/ (the evidence of each check, and offline rebuilds):
* ACL Anthology BibTeX (aclanthology.org/<id>.bib) for papers in the Anthology;
* Crossref (api.crossref.org/works/<doi>) for papers with a DOI;
* the arXiv API (export.arxiv.org) for preprints and for author lists of conference papers
  without a DOI (ICLR, COLM), with the venue confirmed on the official proceedings page or the
  paper's own header (see VENUES below);
* MANUAL entries only where the PDF itself was read (title/authors from its first page) or where
  nothing could be verified (marked [CITATION NEEDED] in `note`).

    python3 scripts/literature/build_references.py          # fetch missing metadata, write .bib
    python3 scripts/literature/build_references.py --offline
"""

from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
META = ROOT / "docs" / "literature" / "metadata"
OUT = ROOT / "paper" / "references.bib"
UA = "literature-check/1.0"

ACL = {  # key: anthology id
    "es2024ragas": "2024.eacl-demo.16", "saadfalcon2024ares": "2024.naacl-long.20",
    "vu2024freshllms": "2024.findings-acl.813", "parcalabescu2024faithfulness": "2024.acl-long.329",
    "jin2024tugofwar": "2024.lrec-main.1466", "xu2024conflicts": "2024.emnlp-main.486",
    "wen2025abstention": "2025.tacl-1.26", "ouyang2025hoh": "2025.acl-long.301",
    "piryani2026temporalqa": "2026.acl-long.1332", "muhamed2026refusalbench": "2026.eacl-long.321",
    "ljubesic2021bertic": "2021.bsnlp-1.5", "obadic2023cxnli": "2023.findings-acl.142",
    "lin2025dynaquest": "2025.findings-acl.1380", "radenovic2026serbianqa": "2026.lrec-1.267",
    "jain2026missing": "2026.findings-eacl.217", "ljubesic2024diet": "2024.sigul-1.23",
    "deyoung2020eraser": "2020.acl-main.408",
    "popovic2015chrf": "W15-3049",
}
DOI = {  # key: doi
    "topic2026soil": "10.3390/info17090859", "hitl2026embedding": "10.1108/DTA-07-2025-0609",
    "dokic2026croatian": "10.3390/app162110901", "papageorgiou2024egov": "10.3390/app14188259",
    "yun2024citizen": "10.1371/journal.pone.0311410", "chen2024rgb": "10.1609/aaai.v38i16.29728",
    "yu2025evalsurvey": "10.1007/978-981-96-1024-2_8", "magesh2025hallucinationfree":
    "10.1111/jels.12413", "yang2024crag": "10.52202/079017-0335",
    "su2024conflictbank": "10.52202/079017-3280", "cohenwang2024contextcite":
    "10.52202/079017-3035", "kirichenko2025abstentionbench": "10.52202/085713-5729",
    "nematov2025attribution": "10.1007/978-3-032-19099-4_23",
    "filipovicpetrovic2025idioms": "10.51663/pnz.65.3.09",
    "kuzman2024pandachat": "10.70314/is.2024.scai.538",
    "markovic2026jurisgraph": "10.62036/ISD.2026.63",
    "orynbek2026veritas": "10.20944/preprints202610.0085.v1",
    "parker2007stratification": "10.1186/1471-2105-8-326",
    "airola2011auc": "10.1016/j.csda.2010.11.018",
    "field2007bootstrapping": "10.1111/j.1467-9868.2007.00593.x",
    "efron1993bootstrap": "10.1007/978-1-4899-4541-9",
    "shapley1953value": "10.1515/9781400881970-018",
    "tian2026predicting": "10.1007/978-3-032-21289-4_24",
}
# statistics and evaluation references requested by Marija (17 Dec 2026); she checks each by DOI
# or on the publisher's page, and the "to verify" note stays until she has done so
# holm1979simple: details given by Marija on 18 Dec 2026 (Scand. J. Stat. 6(2):65-70) and confirmed
# against OpenAlex W2121044470 (docs/literature/metadata/openalex/), so no longer "to verify"
# 21 Dec 2026: geifman2017selective (title on the NeurIPS 2017 proceedings page),
# geifman2019biasreduced (ICLR 2019 header of the PDF), deyoung2020eraser (ACL Anthology
# 2020.acl-main.408) and parker2007stratification (Crossref DOI; BMC Bioinformatics header of the
# PDF) checked against the paper and the official page, and the cited claims read in the PDF
# efron1993bootstrap, field2007bootstrapping, shapley1953value: title, authors, year and venue
# checked against their Crossref records (DOI) on 21 Dec 2026; they are cited only for the method
# their titles name (bootstrap, cluster bootstrap, Shapley value)
TO_VERIFY = {"airola2011auc"}
# Crossref records without authors: authors from the first page of the PDF (21 Dec 2026)
AUTHORS_FROM_PDF = {"kuzman2024pandachat": "Kuzman, Taja and Pavleska, Tanja and Rupnik, Urban "
                                           "and Cigoj, Primož"}
# Author names that the ACL Anthology record spells without the diacritic printed on the first page
# of the paper (PDF in docs/literature/pdfs/, checked 24 Dec 2026)
ACL_NAME_FIX = {"radenovic2026serbianqa": [("Stankovic, Ranka", "Stankovi{\\'c}, Ranka")]}
# arXiv ids fetched into a separate cache file, so the main arxiv.xml is not refetched
ARXIV_EXTRA = {"geifman2017selective": "1705.08500", "geifman2019biasreduced": "1805.08206"}
ARXIV_EXTRA2 = {"martins2025eurollm9b": "2506.04079"}  # a third cache file (21 Dec 2026)
# 22 Dec 2026 (after the fifth review; PDFs read, notes in docs/literature/notes/): a fourth
# cache file
ARXIV_EXTRA3 = {"kuhn2023semantic": "2302.09664", "zheng2023judging": "2306.05685",
                "guo2017calibration": "1706.04599", "tian2026predicting": "2601.14546"}
# 22 Dec 2026, later (identifier given by the reviewer, checked on arXiv, PDF read): a fifth file
ARXIV_EXTRA4 = {"phalod2026selfverification": "2605.02915"}
ARXIV_ID = {  # arXiv id for every key that has one (url/eprint; authors for ARXIV_ONLY)
    "chen2024rgb": "2309.01431", "es2024ragas": "2309.15217", "vu2024freshllms": "2310.03214",
    "asai2024selfrag": "2310.11511", "parcalabescu2024faithfulness": "2311.07466",
    "saadfalcon2024ares": "2311.09476", "tang2024multihoprag": "2401.15391",
    "yan2024corrective": "2401.15884", "jin2024tugofwar": "2402.14409",
    "xu2024conflicts": "2403.08319", "yu2025evalsurvey": "2405.07437",
    "magesh2025hallucinationfree": "2405.20362", "yang2024crag": "2406.04744",
    "wen2025abstention": "2407.18418", "su2024conflictbank": "2408.12076",
    "cohenwang2024contextcite": "2409.00729", "song2025trustscore": "2409.11242",
    "joren2025sufficient": "2411.06037", "liu2025attribot": "2411.15102",
    "ouyang2025hoh": "2503.04800", "wang2025madamrag": "2504.13079",
    "piryani2026temporalqa": "2505.20243", "kirichenko2025abstentionbench": "2506.09038",
    "nematov2025attribution": "2507.04480", "muhamed2026refusalbench": "2510.10390",
    "vres2026gams": "2603.01691", "majithia2026citizenquery": "2602.04064",
    "kostis2026chronological": "2604.14169", "cattan2025conflicts": "2506.08500",
    "goswami2025haltrag": "2509.07475", "jain2026missing": "2512.06476",
    "ramos2026eurollm22b": "2602.05879", "bouke2026gasp": "2607.04223",
    "ljubesic2021bertic": "2104.09243", "martins2025eurollm9b": "2506.04079",
    **ARXIV_EXTRA3, **ARXIV_EXTRA4,
}
# conference papers without DOI or Anthology entry: venue verified on the official page
VENUES = {
    "asai2024selfrag": ("inproceedings", ("The Twelfth International Conference on Learning "
                        "Representations (ICLR 2024)"), 2024,
                        ("https://proceedings.iclr.cc/paper_files/paper/2024/hash/"
                        "25f7be9694d7b32d5cc670927b8091e1-Abstract-Conference.html"), ""),
    "joren2025sufficient": ("inproceedings", ("The Thirteenth International Conference on "
                            "Learning Representations (ICLR 2025)"), 2025,
                            ("https://proceedings.iclr.cc/paper_files/paper/2025/hash/"
                            "33dffa2e3d2ab74a783d1a8c292f66d9-Abstract-Conference.html"), ""),
    "song2025trustscore": ("inproceedings", ("The Thirteenth International Conference on Learning "
                           "Representations (ICLR 2025)"), 2025,
                           ("https://proceedings.iclr.cc/paper_files/paper/2025/hash/"
                           "4c88827decab6c046b881a2c3a99c76f-Abstract-Conference.html"), "Oral"),
    "liu2025attribot": ("inproceedings", ("The Thirteenth International Conference on Learning "
                        "Representations (ICLR 2025)"), 2025,
                        "https://iclr.cc/virtual/2025/poster/30669", ""),
    "wang2025madamrag": ("inproceedings", "Conference on Language Modeling (COLM 2025)", 2025,
                         "https://arxiv.org/abs/2504.13079",
                         ("Venue from the paper's own header (\"Published as a conference paper "
                         "at COLM 2025\")")),
    "geifman2017selective": ("inproceedings", ("Advances in Neural Information Processing "
                             "Systems 30 (NIPS 2017)"), 2017, "https://arxiv.org/abs/1705.08500",
                             ""),
    "geifman2019biasreduced": ("inproceedings", ("International Conference on Learning "
                               "Representations (ICLR 2019)"), 2019,
                               "https://arxiv.org/abs/1805.08206", ""),
    "kuhn2023semantic": ("inproceedings", ("The Eleventh International Conference on Learning "
                         "Representations (ICLR 2023)"), 2023, "https://arxiv.org/abs/2302.09664",
                         ("Venue from the paper's own header (\"Published as a conference paper "
                         "at ICLR 2023\")")),
    "zheng2023judging": ("inproceedings", ("Advances in Neural Information Processing Systems 36 "
                         "(NeurIPS 2023), Datasets and Benchmarks Track"), 2023,
                         "https://arxiv.org/abs/2306.05685",
                         ("Venue from the paper's own header (\"37th Conference on Neural "
                         "Information Processing Systems (NeurIPS 2023) Track on Datasets and "
                         "Benchmarks\")")),
    "guo2017calibration": ("inproceedings", ("Proceedings of the 34th International Conference "
                           "on Machine Learning (ICML 2017), PMLR 70"), 2017,
                           "https://arxiv.org/abs/1706.04599",
                           ("Venue from the paper's own header (\"Proceedings of the 34th "
                           "International Conference on Machine Learning, Sydney, Australia, "
                           "PMLR 70, 2017\")")),
    "tang2024multihoprag": ("inproceedings", "Conference on Language Modeling (COLM 2024)", 2024,
                            "https://arxiv.org/abs/2401.15391",
                            ("Venue stated by the authors (GitHub README); the COLM version may "
                            "carry a different title [CITATION NEEDED: check the COLM 2024 "
                            "proceedings]")),
}
ARXIV_ONLY = ["yan2024corrective", "vres2026gams", "majithia2026citizenquery",
              "kostis2026chronological", "cattan2025conflicts", "goswami2025haltrag",
              "ramos2026eurollm22b", "bouke2026gasp", "martins2025eurollm9b",
              "phalod2026selfverification"]
NOTES = {
    "bouke2026gasp": "v1 titled GASP; v2 (2026) is a major revision and retitle of v1",
    "yu2025evalsurvey": "arXiv 2024; published in the CCIS proceedings in 2025",
    "nematov2025attribution": "ECML PKDD 2025 International Workshops (Porto); Springer CCIS "
                              "vol. 2840, published 2026; arXiv 2025",
    "su2024conflictbank": "Title of the NeurIPS version; arXiv v1: \"... Influence of Knowledge "
                          "Conflicts in LLM\"",
    "orynbek2026veritas": "Preprint, not peer reviewed (Preprints.org)",
    "phalod2026selfverification": "Preprint, not peer reviewed",
}
# Crossref gives the series (LNCS) as the first container title; booktitle from its second
# container title, venue from the arXiv comment ("accepted by ECIR'26 as a full paper")
BOOKTITLE = {"tian2026predicting": ("Advances in Information Retrieval (ECIR 2026), Lecture "
                                    "Notes in Computer Science")}
NOTES["tian2026predicting"] = ("Book title from the Crossref record (second container title); "
                               "ECIR 2026 from the arXiv comment")
# Not cited in the thesis (Marija, 21 Dec 2026: "makni literaturu koja se ne koristi"): their
# metadata and notes stay in docs/literature/, but they are left out of references.bib
UNCITED = {"airola2011auc", "eklund2026thesis", "jain2026missing", "lin2025dynaquest",
           "markovic2026agents", "orynbek2026veritas", "ramos2026eurollm22b",
           "tang2024multihoprag"}
MANUAL = {
    "holm1979simple": """@article{holm1979simple,
  title = {A Simple Sequentially Rejective Multiple Test Procedure},
  author = {Holm, Sture},
  journal = {Scandinavian Journal of Statistics},
  volume = {6},
  number = {2},
  pages = {65--70},
  year = {1979},
  url = {https://openalex.org/W2121044470},
  note = {No DOI; published on JSTOR. Title, author, journal, volume and pages confirmed against OpenAlex W2121044470; the JSTOR stable URL could not be checked automatically (JSTOR blocks automated access) and is to be added by hand}
}""",
    "thakkar2024hrgpt": """@inproceedings{thakkar2024hrgpt,
  title = {Building a Large Language Model for Moderately Resourced Language: A Case of Croatian},
  author = {Thakkar, Gaurish and {\\v{S}}tefanec, Vanja and Farka{\\v{s}}, Da{\\v{s}}a and Tadi{\\'c}, Marko},
  booktitle = {Proceedings of the 35th Central European Conference on Information and Intelligent Systems (CECIIS 2024)},
  address = {Vara{\\v{z}}din, Croatia},
  year = {2024},
  url = {http://archive.ceciis.foi.hr/public/conferences/2024/Proceedings/S6/S6P3.pdf},
  pages = {225--232},
  note = {Title, authors and pages from the PDF (printed page numbers 225-232); the model is published as HR-GPT Beta}
}""",
    "eklund2026thesis": """@mastersthesis{eklund2026thesis,
  title = {[CITATION NEEDED: title]},
  author = {Eklund and {\\"O}sterlund},
  school = {Uppsala University},
  year = {2026},
  url = {https://uu.diva-portal.org/smash/get/diva2:2069095/FULLTEXT02.pdf},
  note = {[CITATION NEEDED] Not verified: the repository blocks automated access; full names and title to be checked by hand}
}""",
    "markovic2026agents": """@inproceedings{markovic2026agents,
  title = {Collaborative {AI} Agents for Legal Text Analysis and Question Answering},
  author = {Markovi{\\'c}, Goran and Me{\\v{s}}trovi{\\'c}, Ana},
  booktitle = {PRO-VE 2026 [CITATION NEEDED]},
  year = {2026},
  note = {[CITATION NEEDED] Not verified: no proceedings record found; known only from a Google Scholar abstract}
}""",
}


def curl(url: str) -> bytes:
    return subprocess.run(["curl", "-s", "-L", "-A", UA, url], stdout=subprocess.PIPE,
                          check=True).stdout


def fetch(offline: bool) -> None:
    (META / "acl").mkdir(parents=True, exist_ok=True)
    (META / "crossref").mkdir(parents=True, exist_ok=True)
    if offline:
        return
    for aid in ACL.values():
        p = META / "acl" / f"{aid}.bib"
        if not p.exists():
            p.write_bytes(curl(f"https://aclanthology.org/{aid}.bib"))
            time.sleep(1)
    for doi in DOI.values():
        p = META / "crossref" / (doi.replace("/", "_") + ".json")
        if not p.exists():
            p.write_bytes(curl(f"https://api.crossref.org/works/{doi}"))
            time.sleep(1)
    p = META / "arxiv_extra.xml"
    if not p.exists():
        ids = ",".join(sorted(ARXIV_EXTRA.values()))
        p.write_bytes(curl(f"https://export.arxiv.org/api/query?id_list={ids}&max_results=100"))
    p = META / "arxiv_extra2.xml"  # added 21 Dec 2026 (EuroLLM-9B report)
    if not p.exists():
        ids = ",".join(sorted(ARXIV_EXTRA2.values()))
        p.write_bytes(curl(f"https://export.arxiv.org/api/query?id_list={ids}&max_results=100"))
    p = META / "arxiv_extra3.xml"  # added 22 Dec 2026
    if not p.exists():
        ids = ",".join(sorted(ARXIV_EXTRA3.values()))
        p.write_bytes(curl(f"https://export.arxiv.org/api/query?id_list={ids}&max_results=100"))
    p = META / "arxiv_extra4.xml"  # added 22 Dec 2026
    if not p.exists():
        ids = ",".join(sorted(ARXIV_EXTRA4.values()))
        p.write_bytes(curl(f"https://export.arxiv.org/api/query?id_list={ids}&max_results=100"))
    p = META / "arxiv.xml"
    if not p.exists():
        ids = ",".join(sorted(set(ARXIV_ID.values()) - set(ARXIV_EXTRA3.values())
                              - set(ARXIV_EXTRA4.values())))
        p.write_bytes(curl(f"https://export.arxiv.org/api/query?id_list={ids}&max_results=100"))


def tex(s: str) -> str:
    return s.replace("&", r"\&").replace("%", r"\%")


def arxiv_meta() -> dict[str, dict]:
    ns = {"a": "http://www.w3.org/2005/Atom"}
    out = {}
    entries = [e for f in ("arxiv.xml", "arxiv_extra.xml", "arxiv_extra2.xml", "arxiv_extra3.xml",
                                "arxiv_extra4.xml")
               for e in ET.parse(META / f).getroot().findall("a:entry", ns)]
    for e in entries:
        aid = re.sub(r"v\d+$", "", e.find("a:id", ns).text.split("/abs/")[-1])
        out[aid] = {"title": " ".join(e.find("a:title", ns).text.split()),
                    "authors": [a.find("a:name", ns).text for a in e.findall("a:author", ns)],
                    "year": int(e.find("a:published", ns).text[:4])}
    return out


def name(n: str) -> str:
    parts = n.split()
    return f"{parts[-1]}, {' '.join(parts[:-1])}" if len(parts) > 1 else n


def fields(entry_type: str, key: str, f: dict) -> str:
    body = ",\n".join(f"  {k} = {{{v}}}" for k, v in f.items() if v not in (None, ""))
    return f"@{entry_type}{{{key},\n{body}\n}}"


def from_crossref(key: str, doi: str, arx: dict) -> str:
    m = json.loads((META / "crossref" / (doi.replace("/", "_") + ".json")).read_text())["message"]
    title = re.sub(r"<[^>]+>|\$\\texttt\{(\w+)\}\$", lambda x: x.group(1) or "",
                   " ".join((m.get("title") or [""])[0].split()))
    authors = " and ".join(f"{a.get('family', '')}, {a.get('given', '')}".strip(", ")
                           for a in m.get("author", []))
    if not authors and key in AUTHORS_FROM_PDF:
        authors = AUTHORS_FROM_PDF[key]
    if not authors and key in ARXIV_ID:  # Crossref record without authors: arXiv list
        authors = " and ".join(name(a) for a in arx[ARXIV_ID[key]]["authors"])
    ct = html.unescape((m.get("container-title") or [""])[0])
    year = (m.get("issued", {}).get("date-parts") or [[None]])[0][0]
    t = m.get("type")
    # Crossref chapter titles carry the chapter number ("17. A Value ..."), which is not part of
    # the title; this held only for entries still to verify, so shapley1953value printed it
    if key in TO_VERIFY or t == "book-chapter":
        title = re.sub(r"^\d+\.\s+", "", title)
    if t == "journal-article":
        etype, f = "article", {"journal": ct, "volume": m.get("volume"), "number": m.get("issue"),
                               "pages": m.get("page") or m.get("article-number")}
    elif t in ("book", "monograph"):
        etype, f = "book", {"publisher": m.get("publisher")}
    elif t == "book-chapter" and key in TO_VERIFY:  # older chapter entries stay as they were
        etype, f = "incollection", {"booktitle": ct, "publisher": m.get("publisher"),
                                    "pages": m.get("page")}
    elif t == "posted-content":
        etype, f = "misc", {"howpublished": "Preprints.org"}
    else:
        etype, f = "inproceedings", {"booktitle": BOOKTITLE.get(key, ct), "pages": m.get("page")}
    f = {"title": tex(title), "author": authors, **f, "year": year, "doi": m.get("DOI")}
    if key in ARXIV_ID:
        f["eprint"], f["archivePrefix"] = ARXIV_ID[key], "arXiv"
    if key in NOTES:
        f["note"] = NOTES[key]
    return fields(etype, key, f)


def to_verify(bib: str) -> str:
    """Add "to verify" to the note field (or add the field)."""
    m = re.search(r"note = [{\"](.*)[}\"]", bib)
    if m:
        return bib[:m.start(1)] + "to verify; " + bib[m.start(1):]
    return re.sub(r"\s*\}\s*$", ",\n  note = {to verify}\n}", bib.rstrip())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    fetch(ap.parse_args().offline)
    arx = arxiv_meta()
    entries = []
    for key, aid in ACL.items():
        bib = (META / "acl" / f"{aid}.bib").read_text(encoding="utf-8")
        for old, new in ACL_NAME_FIX.get(key, []):
            bib = bib.replace(old, new)
        bib = re.sub(r"^@(\w+)\{[^,]+,", lambda m: f"@{m.group(1)}{{{key},", bib.strip(), count=1)
        entries.append((key, bib))
    for key, doi in DOI.items():
        entries.append((key, from_crossref(key, doi, arx)))
    for key, (etype, venue, year, url, note) in VENUES.items():
        a = arx[ARXIV_ID.get(key) or ARXIV_EXTRA[key]]
        entries.append((key, fields(etype, key, {
            "title": tex(a["title"]), "author": " and ".join(name(x) for x in a["authors"]),
            "booktitle": venue, "year": year, "url": url,
            "eprint": ARXIV_ID.get(key) or ARXIV_EXTRA[key],
            "archivePrefix": "arXiv", "note": note})))
    for key in ARXIV_ONLY:
        a = arx[ARXIV_ID[key]]
        entries.append((key, fields("misc", key, {
            "title": tex(a["title"]), "author": " and ".join(name(x) for x in a["authors"]),
            "year": a["year"], "eprint": ARXIV_ID[key], "archivePrefix": "arXiv",
            "url": f"https://arxiv.org/abs/{ARXIV_ID[key]}", "note": NOTES.get(key, "")})))
    entries += list(MANUAL.items())
    entries = [(k, to_verify(b) if k in TO_VERIFY else b) for k, b in entries]
    entries = [(k, b) for k, b in entries if k not in UNCITED]
    entries.sort()
    header = ("% Generated by scripts/literature/build_references.py from verified metadata\n"
              "% (docs/literature/metadata/). Do not edit by hand; edit the script.\n\n")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(header + "\n\n".join(b for _, b in entries) + "\n", encoding="utf-8")
    print(f"{len(entries)} entries -> {OUT}")


if __name__ == "__main__":
    main()
