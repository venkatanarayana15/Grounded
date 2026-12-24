"""Lightweight TF-IDF embeddings (no paid API, no model download).

Each text becomes a sparse embedding vector over word + character n-grams,
weighted by inverse document frequency across the reference sentences.
Cosine similarity between claim and evidence embeddings gives a semantic-ish
score that complements exact word overlap: paraphrases sharing stems and
sub-words score higher than unrelated text.
"""
from __future__ import annotations

import math
import re
from collections import Counter


def _features(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    feats = list(words)
    for w in words:
        for n in (3, 4):
            feats += [w[i:i + n] for i in range(len(w) - n + 1)]
    return feats


class TfidfEmbedder:
    def __init__(self, corpus: list[str]):
        self.idf: dict[str, float] = {}
        docs = [_features(d) for d in corpus]
        n = max(len(docs), 1)
        df = Counter()
        for doc in docs:
            df.update(set(doc))
        for term, count in df.items():
            self.idf[term] = math.log((n + 1) / (count + 1)) + 1.0

    def embed(self, text: str) -> dict[str, float]:
        counts = Counter(_features(text))
        vec = {t: (1 + math.log(c)) * self.idf.get(t, 1.0) for t, c in counts.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {t: v / norm for t, v in vec.items()}


def cosine(a: dict[str, float], b: dict[str, float]) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(v * b.get(t, 0.0) for t, v in a.items())
