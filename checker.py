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

from embeddings import TfidfEmbedder, cosine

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


SYNONYMS = {
    "get": "receive", "gets": "receive", "got": "receive",
    "buy": "purchase", "bought": "purchase",
    "send": "process", "sent": "process",
    "money": "payment", "cash": "payment",
    "item": "product", "goods": "product",
    "broken": "damaged", "damage": "damaged",
    "arrive": "arrives", "arrived": "arrives",
    "ask": "request", "asks": "request",
    "full": "complete", "entire": "complete",
}

NUMBER_WORDS = {
    "one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
    "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10",
    "fourteen": "14", "fifteen": "15", "thirty": "30", "sixty": "60",
    "ninety": "90", "hundred": "100",
}


def stem(word: str) -> str:
    word = SYNONYMS.get(word, word)
    for suffix in ("ingly", "edly", "ing", "edly", "ed", "able", "ible", "ies", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            word = word[: -len(suffix)] + ("y" if suffix == "ies" else "")
            break
    return SYNONYMS.get(word, word)


def content_words(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9][a-z0-9\-']*", normalize(text))
    return {stem(w) for w in words if w not in STOPWORDS and len(w) > 2}


def numbers_in(text: str) -> set[str]:
    # Numbers, percentages, money-ish and date-ish tokens, commas removed.
    raw = re.findall(r"\d[\d,]*\.?\d*%?", text)
    found = {r.replace(",", "").rstrip(".") for r in raw if r.strip(".,%")}
    for word in re.findall(r"[a-z]+", normalize(text)):
        if word in NUMBER_WORDS:
            found.add(NUMBER_WORDS[word])
    return found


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

    embedder = TfidfEmbedder(reference_sentences)
    claim_vec = embedder.embed(claim)
    best_sentence, best_overlap = None, 0.0
    for sentence in reference_sentences:
        ref_words = content_words(sentence)
        if not ref_words:
            continue
        overlap = len(claim_words & ref_words) / len(claim_words)
        # Blend exact overlap with TF-IDF embedding cosine (paraphrase help).
        blended = 0.7 * overlap + 0.3 * cosine(claim_vec, embedder.embed(sentence))
        if blended > best_overlap:
            best_sentence, best_overlap = sentence, blended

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
            claim, "UNSUPPORTED" if best_overlap >= 0.8 else "NEEDS_A_CLOSER_LOOK",
            round(best_overlap, 3), best_sentence,
            "Contradicts evidence: negation differs from reference.",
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


def omitted_facts(reference: str, answer: str) -> list[str]:
    """Reference sentences the answer never touches (stretch goal).

    A reference sentence counts as covered when at least 35% of its content
    words appear somewhere in the answer.
    """
    answer_words = content_words(answer)
    omitted = []
    for sentence in split_reference(reference):
        words = content_words(sentence)
        if words and len(words & answer_words) / len(words) < 0.35:
            omitted.append(sentence)
    return omitted


def summarize(verdicts: list[ClaimVerdict]) -> dict[str, int]:
    counts = {"SUPPORTED": 0, "NEEDS_A_CLOSER_LOOK": 0, "UNSUPPORTED": 0}
    for v in verdicts:
        counts[v.verdict] = counts.get(v.verdict, 0) + 1
    return counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check whether an AI answer is grounded in a reference.")
    parser.add_argument("reference", help="Path to reference/policy text file, or '-' for stdin")
    parser.add_argument("answer", help="Path to AI answer text file, or '-' for stdin")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args(argv)

    def read(path: str) -> str:
        return sys.stdin.read() if path == "-" else open(path, encoding="utf-8").read()

    reference_text, answer_text = read(args.reference), read(args.answer)
    verdicts = check(reference_text, answer_text)
    omitted = omitted_facts(reference_text, answer_text)
    if args.json:
        print(json.dumps({
            "summary": summarize(verdicts),
            "claims": [asdict(v) for v in verdicts],
            "omitted_facts": omitted,
        }, indent=2))
    else:
        counts = summarize(verdicts)
        print(
            f"Summary: {counts['SUPPORTED']} supported, "
            f"{counts['NEEDS_A_CLOSER_LOOK']} needs a closer look, "
            f"{counts['UNSUPPORTED']} unsupported\n"
        )
        for v in verdicts:
            print(f"[{v.verdict}] ({v.score:.2f}) {v.claim}")
            print(f"  reason: {v.reason}")
            if v.evidence:
                print(f"  evidence: {v.evidence}")
        if omitted:
            print("\nPossibly omitted reference facts:")
            for fact in omitted:
                print(f"  - {fact}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
