# Evaluation summary (generated)

Hit@k = at least one acceptable FAQ ID among the top-k returned. 'Gold dept' retrieval uses the labelled department (isolates the retriever); 'after router' uses whatever the classifier predicted (end-to-end). Branch accuracy counts a prediction correct if it is in the item's acceptable branches (3 ambiguous items accept clarify or rag).

### Keyword rules router (offline, deterministic)

Run at 2026-12-09T20:45:18 · classifier sources: rules=44 · embedder `sentence-transformers/all-MiniLM-L6-v2|onnx` · held-out hash ok: True

| metric | held-out (n=30) | dev (n=14) | all (n=44) |
|---|---|---|---|
| Sentiment accuracy | 30/30 (100%) | 14/14 (100%) | 44/44 (100%) |
| Department accuracy | 25/30 (83%) | 11/14 (79%) | 36/44 (82%) |
| End-to-end branch accuracy | 28/30 (93%) | 12/14 (86%) | 40/44 (91%) |
| Missed mandatory escalations | 0/10 [] | 0/3 [] | 0/13 [] |
| Unnecessary escalations | 2/20 ['E26', 'E44'] | 2/11 ['E27', 'E37'] | 4/31 ['E26', 'E27', 'E37', 'E44'] |
| Retrieval Hit@1 / Hit@3, gold dept | 11 / 15 of 16 | 6 / 8 of 8 | 17 / 23 of 24 |
| Retrieval Hit@1 / Hit@3, after router | 9 / 13 of 16 | 5 / 7 of 8 | 14 / 20 of 24 |
| Insufficient evidence detected | 1/2 missed ['E44'] | 1/2 missed ['E37'] | 2/4 missed ['E37', 'E44'] |
| Median / max latency (ms) | 24.1 / 36.6 | 23.1 / 281.9 | 23.9 / 281.9 |

### Structured LLM router (live)

*Not run yet - see the live commands in the README.*

## Controlled comparisons (gold department, all 24 eligible queries)

| comparison | variant | result |
|---|---|---|
| C1 scope | filter inside query (chosen) | Hit@3 23/24; always 3 results |
| C1 scope | global top-3, then drop other depts | Hit@3 23/24; fewer than 3 results left in 10/24 queries |
| C1 scope | global top-3, no filter | Hit@3 23/24; 11 wrong-department results; 2 employee-only FAQs shown to 14 customer queries |
| C2 depth | top-1 | Hit 17/24 |
| C2 depth | top-3 | Hit 23/24 (rescued: E06, E07, E18, E28, E30, E32) |
| C4 embedded text | question + answer (chosen) | Hit@1 17/24, Hit@3 23/24 |
| C4 embedded text | question only | Hit@1 19/24, Hit@3 21/24 |

C3 (keyword vs LLM router): LLM run not available yet - run: eval\run_eval.py --router llm

Evidence-gate threshold MIN_SIMILARITY = 0.34 chosen on the dev split only (10/10 dev points separated; tied range [0.31, 0.38]). Only 2 dev 'insufficient evidence' examples - this threshold is a weak, small-sample choice; the LLM generator's own 'insufficient' judgement is the second line of defence.
