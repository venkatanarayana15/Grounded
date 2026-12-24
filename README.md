# Grounded or not

A small deterministic checker: given a reference/policy document and an AI
answer, it splits the answer into claims and verdicts each claim as
**SUPPORTED**, **NEEDS_A_CLOSER_LOOK**, or **UNSUPPORTED**, with the best-matching
evidence snippet from the reference.

No paid API. The core checker is Python standard library only.

## Run (one command)

```bash
python checker.py examples/reference.txt examples/answer_supported.txt
python checker.py examples/reference.txt examples/answer_unsupported.txt
python checker.py examples/reference.txt examples/answer_partial.txt
```

JSON output: add `--json`.

## Tests

```bash
python tests/test_checker.py
# or: python -m pytest tests -q
```

## Web UI (Render)

```bash
pip install -r requirements.txt
python app.py   # http://127.0.0.1:8000
```

`render.yaml` is included for one-click Render deployment.
API: `POST /api/check` with `{"reference": "...", "answer": "..."}`.

## How it works

1. Split the answer into claims (sentences) and the reference into sentences.
2. For each claim, score content-word overlap against every reference sentence.
3. Numbers/dates in a claim that do not appear in the reference flag it
   UNSUPPORTED even if surrounding words match.
4. Negation mismatch against the best evidence downgrades to NEEDS_A_CLOSER_LOOK for
   human review.
5. Thresholds: overlap >= 0.65 SUPPORTED, >= 0.35 NEEDS_A_CLOSER_LOOK, else UNSUPPORTED.

## Examples

`examples/` contains a refund-policy reference and three answers:
supported, unsupported (wrong 90-day window, invented store credit), and
in-between (true refund timing plus an invented support claim).

## Limitations / what I would change

- Keyword overlap misses paraphrases and synonyms; embeddings would help.
- Negation handling is a flag, not real contradiction detection.
- Does not yet flag omitted required facts from the reference.
- Claim splitting is sentence-based; compound claims should be split finer.

## Workflow & accuracy

Workflow: paste policy → paste AI answer → check claims → review flagged
claims and possibly omitted reference facts. The UI and CLI both show a
summary count plus omitted-fact flags.

Accuracy improvements: word stemming, small synonym map (get/receive,
buy/purchase, broken/damaged), number-word normalisation (thirty = 30),
number-mismatch detection, and contradiction detection via negation flips.

Measure it: `python evaluate.py` runs 10 hand-labelled cases
(supported / unsupported / needs-a-closer-look, including contradiction
and off-topic) and reports accuracy. This is a small synthetic set, not a
real-world accuracy claim.

## Embeddings

`embeddings.py` builds lightweight TF-IDF embedding vectors (word + character
n-grams, IDF-weighted, cosine similarity) with no model download or paid API.
The checker blends embedding cosine (30%) with exact content-word overlap
(70%), so paraphrased claims score closer to their evidence while invented
numbers and contradictions are still flagged by the rule layer.
