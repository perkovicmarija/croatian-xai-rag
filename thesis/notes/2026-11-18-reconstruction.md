# 2026-11-18: KI documentation before the 2nd amendment, reconstructed from its markup

## Problem

192 of the 320 KI answers (21.04.–10.05.2022) predate the 2nd amendment (11.05.2022). The
documents valid then (original of 01.04.2022 and 1st amendment of 20.04.2022) are no longer
published; only the 2nd-amendment documents exist. The 2nd amendment marks its changes ("jasno
istaknute", notice of 11.05.2022): struck = old text, highlighted = new text. Restoring the
struck text and removing the highlighted text gives the wording before 11.05.2022 (decision
18 Nov 2026, option b).

## Check: relative to the 1st amendment or to the original?

The amendment notices list what changed:
- 20.04.2022 (1st amendment): UzP and Prilog 6.
- 11.05.2022 (2nd amendment): UzP "Troškovi plaća osoblja", Obrazac 5 (cells unlocked),
  Prilog 3 quality checklist, links in Prilozi 4 and 5, Prilog 6, and instructions in the
  application form.

Markup found in the 2nd-amendment documents (struck / highlighted):

| Document | Pages | Changes |
| --- | --- | --- |
| UzP | 10, 24–29, 46, 51 | DOH (pozicija 4.3.1.) → Obrazac P-PPI; staff-cost period "objave Poziva" → "predaje projektnog prijedloga"; new rules for newly employed staff; "/tehnologije" added to "proizvod/usluga"; "tijela" struck; DNSH added to the glossary |
| Prilog 3 | 6, 10–15 | the same DOH → P-PPI and "/tehnologije" edits; sales → export in the 1.3 formula; staff-cost period |
| Prilog 4, 5 | 3, 6 / 21–22 | link www.planoporavka.gov.hr → fondovieu.gov.hr/portal |
| Prilog 6 | 3–4 | staff-cost period; newly employed staff |
| Prilozi 1, 2, 7; Obrasci 2–5 | – | no struck text (forms only highlight the "2. izmjena Poziva" label) |

Conclusions by document:
- **Prilozi 3, 4, 5**: changed only by the 2nd amendment, so the markup is the difference to
  the 1st amendment, which equals the original here. **Reconstruction exact.**
- **Prilozi 1, 2, 7 and the forms**: no markup and not listed as changed. **Text unchanged.**
- **UzP and Prilog 6**: changed by both amendments. The markup is most likely relative to the
  1st amendment:
  - no markup refers to the 1st amendment; the running header is "2. Izmjena Poziva";
  - the UzP edits outside "Troškovi plaća osoblja" (DOH → P-PPI, "/tehnologije") repeat edits
    in Prilog 3, which only the 2nd amendment changed, so the notice's summary is incomplete
    rather than the markup being cumulative.

  This cannot be proven without the 1st-amendment documents. One official answer points the
  other way: KI 3.10 (29.04.2022, before the 2nd amendment) already states "minimalno za mjesec
  koji prethodi mjesecu u kojem se podnosi projektni prijedlog", which the 2nd amendment marks
  as new. The answer may have anticipated the change; the notice lists this part as changed on
  11.05. **Reconstruction probable.**

## Implementation (`croer.data.corpus`)

For every KI 2nd-amendment document, a separate version `amend1_reconstructed` is built:
- validity 20.04.2022–11.05.2022;
- fields `reconstructed_from_markup = true`, `reconstructed_from` and
  `reconstruction_confidence` (exact / unchanged / probable);
- text from the review strings: `~~struck~~` restored, `<mark>highlighted</mark>` removed;
  tables cell by cell.

Example (UzP p. 10, after reconstruction): "Izvor provjere: Obrazac GFI-POD AOP 128 i 129)
(odnosno DOH (pozicija 4.3.1.)/ poslovne knjige …".

The corpus now has 132 documents and 9,006 passages (12 reconstructed KI documents). In
`eval.jsonl`, the 192 questions answered before 11.05.2022 get the reconstructed versions in
`valid_doc_ids` and `valid_version_status = reconstructed_probable` (the weakest family, UzP).
The other 127 dated KI questions are `exact`.

**Reporting (decision):** KI results are shown twice, on the 127 questions with the exact
version and on all questions using the reconstruction.

Limits:
- the reconstruction covers only what the 2nd amendment marks;
- unmarked edits, if any, cannot be recovered;
- changes made by the 1st amendment are not visible at all.
