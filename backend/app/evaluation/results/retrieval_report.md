# Retrieval evaluation

Generated 2026-12-26 14:59 - K = 4, 37 answerable questions.

| Group | Configuration | K | Hit@K | Precision@K | Recall@K | MRR@10 | ms/query |
|---|---|---|---|---|---|---|---|
| production | hybrid + rerank, routing off, chunk 900 | 4 | 1.000 | 0.613 | 1.000 | 0.973 | 278.4 |
| A. method | dense only (MiniLM) | 4 | 0.973 | 0.473 | 0.950 | 0.965 | 4.1 |
| A. method | BM25 only | 4 | 0.973 | 0.514 | 0.973 | 0.920 | 0.6 |
| A. method | hybrid (dense + BM25, RRF) | 4 | 1.000 | 0.514 | 0.977 | 0.959 | 4.3 |
| A. method | dense + rerank | 4 | 1.000 | 0.581 | 0.991 | 0.973 | 279.0 |
| A. method | hybrid + rerank | 4 | 1.000 | 0.613 | 1.000 | 0.973 | 319.6 |
| B. routing | routing = off | 4 | 1.000 | 0.613 | 1.000 | 0.973 | 312.2 |
| B. routing | routing = boost | 4 | 1.000 | 0.615 | 1.000 | 0.973 | 367.8 |
| B. routing | routing = filter | 4 | 1.000 | 0.613 | 0.986 | 0.973 | 448.5 |
| C. chunking | naive fixed 700/100, raw text (guide baseline) | 4 | 0.946 | 0.885 | 0.901 | 0.935 | 339.7 |
| C. chunking | naive fixed 700/100, dense only | 4 | 0.892 | 0.770 | 0.869 | 0.871 | 4.7 |
| C. chunking | section-aware, chunk 400/60 | 4 | 1.000 | 0.779 | 0.977 | 0.986 | 223.5 |
| C. chunking | section-aware, chunk 1500/200 | 4 | 1.000 | 0.608 | 1.000 | 0.973 | 352.2 |
| C. chunking | section-aware, chunk 900/120 (production) | 4 | 1.000 | 0.613 | 1.000 | 0.973 | 328.9 |
| D. faq dedupe | no dedupe (938 chunks), dense only | 4 | 0.946 | 0.905 | 0.914 | 0.946 | 14.9 |
| D. faq dedupe | dedupe (398 chunks), dense only | 4 | 0.973 | 0.473 | 0.950 | 0.965 | 8.3 |
| D. faq dedupe | no dedupe (938 chunks), hybrid + rerank | 4 | 0.946 | 0.885 | 0.914 | 0.952 | 299.7 |
| D. faq dedupe | dedupe (398 chunks), hybrid + rerank | 4 | 1.000 | 0.613 | 1.000 | 0.973 | 362.8 |
| E. embeddings | all-MiniLM-L6-v2, dense only | 4 | 0.973 | 0.473 | 0.950 | 0.965 | 4.5 |
| E. embeddings | all-MiniLM-L6-v2, hybrid + rerank | 4 | 1.000 | 0.613 | 1.000 | 0.973 | 386.3 |
| E. embeddings | bge-small-en-v1.5, dense only | 4 | 1.000 | 0.568 | 1.000 | 0.973 | 6.7 |
| E. embeddings | bge-small-en-v1.5, hybrid + rerank | 4 | 1.000 | 0.626 | 1.000 | 0.973 | 382.7 |
| F. top-k | top_k = 3 | 3 | 1.000 | 0.694 | 0.977 | 0.973 | 358.7 |
| F. top-k | top_k = 4 | 4 | 1.000 | 0.613 | 1.000 | 0.973 | 341.4 |
| F. top-k | top_k = 5 | 5 | 1.000 | 0.552 | 1.000 | 0.973 | 341.1 |
| F. top-k | top_k = 6 | 6 | 1.000 | 0.509 | 1.000 | 0.973 | 347.9 |
| H. pool | candidate_pool = 10 | 4 | 1.000 | 0.613 | 1.000 | 0.973 | 367.6 |
| H. pool | candidate_pool = 20 | 4 | 1.000 | 0.608 | 1.000 | 0.973 | 568.6 |
| H. pool | candidate_pool = 30 | 4 | 1.000 | 0.608 | 1.000 | 0.973 | 866.4 |

## Production config by question type

| Type | n | Hit@K | Recall@K |
|---|---|---|---|
| adversarial | 1 | 1.000 | 1.000 |
| comparison | 1 | 1.000 | 1.000 |
| conditional | 6 | 1.000 | 1.000 |
| conflict | 1 | 1.000 | 1.000 |
| cross-document | 1 | 1.000 | 1.000 |
| direct | 11 | 1.000 | 1.000 |
| explicit-exclusion | 1 | 1.000 | 1.000 |
| multi-condition | 6 | 1.000 | 1.000 |
| multi-part | 1 | 1.000 | 1.000 |
| numerical | 5 | 1.000 | 1.000 |
| paraphrased | 3 | 1.000 | 1.000 |

## Abstention gate (reranker score threshold)

| Threshold | Answerable questions keeping evidence | Unanswerable rejected before LLM |
|---|---|---|
| -8 | 37/37 | 1/4 |
| -6 | 37/37 | 1/4 |
| -5 | 37/37 | 1/4 |
| -4 | 37/37 | 1/4 |
| -3 | 37/37 | 1/4 |
| -2 | 37/37 | 2/4 |
| -1 | 37/37 | 2/4 |
| 0 | 36/37 | 2/4 |
| 1 | 36/37 | 2/4 |
| 2 | 35/37 | 2/4 |
