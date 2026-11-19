# 2026-11-19: Pilot chain and dry run on 3 questions

## Chain (scripts/pilot/run_pilot.sh RUN [questions])
1. Scenarios S0–S5 + E2E (`croer.data.scenarios`): 30 pilot questions → 180 controlled
   scenarios + 30 E2E. Built: S0/S1/S5 28 each (2 questions without any draft gold), S2 23
   (3 natural: superseded official answers; 20 synthetic numeric edits), S3 11 (version
   counterpart with changed content), S4 23 (provisional definition). Not applicable cases are
   recorded with a reason.
2. Generation, PBS GPU job (`croer.generation.runner`, `scripts/supek/pilot_generate.pbs`): answer
   (JSON), sufficiency f(S) for all 32 subsets, contradiction for 10 pairs, support (verifier),
   answer log-prob for full / empty / 5 leave-one-out contexts, B0 without context. All calls
   cached (`cache/llm/<model>.jsonl`).
3. Judge (login node, `scripts/pilot/judge_answers.py`): gpt-6-luna, key facts + official answer
   with amendments; correct 1 / 0.5 / 0.
4. Analysis (`scripts/pilot/analyze.py`, venv `pilot`): features z = [r, s, c, t, a, u],
   baselines A1–A5, ablations M1–M6 (= XES), oracle; AURC, selective accuracy at 80% coverage,
   abstention P/R/F1 per scenario; leave-one-question-out CV for combiners.

## Dry run (npoo_ki:1.4, 3.78, 5.153; run `dryrun`)
- First GPU job 1883510 failed for all models: transformers 5 returns a `BatchEncoding` from
  `apply_chat_template(tokenize=True)`, which is not a dict, so keys went into the prompt.
  Fixed (`Backend.render`), checked with all three tokenizers; prompt about 2,000 tokens.
- Job 1883522: 781 calls per model; Qwen3.5-9B 58 s, Gemma 4 12B 86 s, EuroLLM-9B 44 s (after
  model loading, about 1.5 min each). Full pilot estimate: about 10 × these calls per model.
- Judge: 34 answers judged, 0 parse errors. Analysis ran end to end. Numbers from 3 questions
  are not meaningful and are not reported.

## Findings to carry into the pilot
- **Abstention flag unreliable**: models write "Dokumenti ne sadrže informacije ..." with
  `suzdrzavanje: false` (Gemma) or set the flag with a real answer (EuroLLM). Abstention = flag
  or an abstention phrase in the answer (`parse_answer`); the judge's abstention flag is kept
  for comparison.
- **Gemma's yes/no probabilities are saturated** (support always 1.00; sufficiency mostly 0 or
  1), so its s, c and verifier features carry little graded information. Qwen's f(∅) is 0.00
  everywhere (no parametric sufficiency), EuroLLM's 0.07–0.27.
- **Draft key facts include pointers** ("upućuje na Prilog 6"); answers that omit the pointer
  are judged partial. To fix in Marija's review of the key facts.
- **Synthetic edits** first hit enumeration markers ("5.:"); the rule now skips enumeration and
  references (članak, točka, prilog, obrazac, codes) and prefers dates, amounts, percentages.
  Edits still often touch a number the answer does not depend on (`in_answer = false` in the
  3 dry-run questions).
- **S3 coverage**: only 11 of 30 KI questions have a gold passage whose other version differs;
  the change is not always relevant to the question (`change_relevance = unverified`).
