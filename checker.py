#!/usr/bin/env python3
"""Grounded or not: deterministic per-claim groundedness checker.

Takes a reference/policy text and an AI answer, splits the answer into
claims (sentences), and verdicts each claim against the reference:
SUPPORTED / NEEDS_A_CLOSER_LOOK / UNSUPPORTED, with the best-matching evidence snippet.

No paid API, no external dependencies. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "to", "of", "in", "on", "at", "for", "with", "by", "and", "or", "but",
    "if", "then", "than", "that", "this", "it", "its", "as", "from", "into",
    "you", "your", "we", "our", "they", "their", "he", "she", "his", "her",
    "will", "would", "can", "could", "should", "may", "might", "must",
    "do", "does", "did", "have", "has", "had", "not", "no", "yes",
    "per", "via", "within", "after", "before", "over", "under", "about",
}

NEGATIONS = {"not", "no", "never", "none", "cannot", "can't", "won't", "n't"}


@dataclass
class ClaimVerdict:
    claim: str
    verdict: str  # SUPPORTED | NEEDS_A_CLOSER_LOOK | UNSUPPORTED
    score: float
    evidence: str | None
    reason: str


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def content_words(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9][a-z0-9\-']*", normalize(text))
    return {w for w in words if w not in STOPWORDS and len(w) > 2}


def numbers_in(text: str) -> set[str]:
    # Numbers, percentages, money-ish and date-ish tokens, commas removed.
    raw = re.findall(r"\d[\d,]*\.?\d*%?", text)
    return {r.replace(",", "").rstrip(".") for r in raw if r.strip(".,%")}


def split_claims(answer: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", answer.strip())
    return [p.strip(" -*\t") for p in parts if len(p.strip()) > 3]


def split_reference(reference: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", reference.strip())
    return [p.strip(" -*\t") for p in parts if len(p.strip()) > 3]


def has_negation(text: str) -> bool:
    words = set(re.findall(r"[a-z']+", normalize(text)))
    return bool(words & NEGATIONS)


def check_claim(claim: str, reference_sentences: list[str], reference_text: str) -> ClaimVerdict:
    claim_words = content_words(claim)
    if not claim_words:
        return ClaimVerdict(claim, "UNSUPPORTED", 0.0, None, "No checkable content words.")

    best_sentence, best_overlap = None, 0.0
    for sentence in reference_sentences:
        ref_words = content_words(sentence)
        if not ref_words:
            continue
        overlap = len(claim_words & ref_words) / len(claim_words)
        if overlap > best_overlap:
            best_sentence, best_overlap = sentence, overlap

    claim_numbers = numbers_in(claim)
    ref_numbers = numbers_in(reference_text)
    missing_numbers = claim_numbers - ref_numbers

    # A claim stating a number/date absent from the reference is a red flag,
    # even if the surrounding words match.
    if missing_numbers:
        return ClaimVerdict(
            claim, "UNSUPPORTED", round(best_overlap, 3), best_sentence,
            f"Numbers not in reference: {', '.join(sorted(missing_numbers))}.",
        )

    # Negation flip vs best evidence: likely contradiction.
    if best_sentence and has_negation(claim) != has_negation(best_sentence) and best_overlap >= 0.5:
        return ClaimVerdict(
            claim, "NEEDS_A_CLOSER_LOOK", round(best_overlap, 3), best_sentence,
            "Wording matches evidence but negation differs; needs human check.",
        )

    if best_overlap >= 0.65 and not missing_numbers:
        verdict, reason = "SUPPORTED", "Most content words and all numbers appear in evidence."
    elif best_overlap >= 0.35:
        verdict, reason = "NEEDS_A_CLOSER_LOOK", "Some content matches evidence; rest is unverified."
    else:
        verdict, reason = "UNSUPPORTED", "Little or no overlap with reference."

    return ClaimVerdict(claim, verdict, round(best_overlap, 3), best_sentence, reason)


def check(reference: str, answer: str) -> list[ClaimVerdict]:
    sentences = split_reference(reference)
    return [check_claim(c, sentences, reference) for c in split_claims(answer)]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check whether an AI answer is grounded in a reference.")
    parser.add_argument("reference", help="Path to reference/policy text file, or '-' for stdin")
    parser.add_argument("answer", help="Path to AI answer text file, or '-' for stdin")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args(argv)

    def read(path: str) -> str:
        return sys.stdin.read() if path == "-" else open(path, encoding="utf-8").read()

    verdicts = check(read(args.reference), read(args.answer))
    if args.json:
        print(json.dumps([asdict(v) for v in verdicts], indent=2))
    else:
        for v in verdicts:
            print(f"[{v.verdict}] ({v.score:.2f}) {v.claim}")
            print(f"  reason: {v.reason}")
            if v.evidence:
                print(f"  evidence: {v.evidence}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
