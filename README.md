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
