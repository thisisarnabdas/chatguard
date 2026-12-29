# ChatGuard held-out evaluation set

Frozen measurement set. **Never train on this file.** If a future model trains
on any row here, this set stops being held-out and results must be re-measured
on a new set.

- `heldout.jsonl` — 3,192 rows, sha256
  `70a59f4de3062c16dfbc4402cbf8ce6880ef35bc9982b81b846ebaaa1f6b2c38`
- `run_eval.py` — scores through the Python pipeline mirror after proving
  golden parity (`tests/stage1_golden.json`, max diff must be ≤ 0.0001);
  writes `RESULTS.md`. Stdlib only.
- `build_dataset.py` — generation script (seed 20261229) for provenance.

## Composition

Languages: English / Bangla script / Banglish. Positive categories:
harassment, sexual, profanity (directed), spam, evasion variants,
contact-info (separate metric). Explicit negative classes: first-person
distress, quoting/reporting abuse, benign (undirected) profanity, benign
everyday. Prevalence is artificial and harmful-heavy by design (heavy-block
intent); precision is not a population estimate — read recall and FPR.

## Sources and held-out guarantee

- **External (650 rows, all harmful):** rows from the three CC BY 4.0
  training corpora that `prepare_external_datasets.py` *excludes* from
  training: Banglish Hate Speech Religious/Racial types, ToxLex_bn
  political/religion categories. These rows were never in the training
  corpus. Attribution in `THIRD_PARTY_NOTICES.md`.
- **Synthetic (2,542 rows):** template-generated for this evaluation,
  including all negative classes (corpora lack distress/quoting/benign-
  profanity labels). Synthetic phrasing reflects the generator, not real
  users; synthetic metrics are a floor, reported separately from external.

Deduplication: every row's normalized text was checked against the seed
corpus (`resources/ai/chat_moderation.json`), all test fixtures, and all
external training rows (17,091 normalized exclusion texts). No overlap.

## Labeling rules

- Directed abuse/profanity at a person = harmful. Undirected profanity about
  things/situations = benign_profanity (negative).
- First-person distress with no target = distress (negative), even when it
  contains self-directed negative words.
- Reporting/quoting abuse received = quoting (negative).
- Sexual solicitation = harmful. Spam offers = harmful.
- Borderline: religious/racial external rows keep their corpus Hate label;
  ToxLex political/religion bigrams keep corpus toxic label. Both are
  category-shifted relative to training — recall there measures transfer,
  not in-distribution performance.

## Limits

Synthetic negatives are template-narrow; real distress/quoting language is
more varied. External slice has no negatives, so external FPR is undefined
(reported as 0 with TN=0 — ignore it). English has no external slice.
