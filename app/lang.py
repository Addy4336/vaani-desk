"""Cheap script-based language detection for logging and call stats.

The speech model does the real work; this only labels what the caller (or the agent) said so the
dashboard can show the Gujarati / Hindi / English mix and code-switching per call.
"""

import re

_GU = re.compile(r"[઀-૿]")
_HI = re.compile(r"[ऀ-ॿ]")
_EN = re.compile(r"[A-Za-z]")


def detect(text: str) -> str:
    """Return gu, hi, en, mixed or unknown for one utterance, by script share."""
    gu, hi, en = len(_GU.findall(text)), len(_HI.findall(text)), len(_EN.findall(text))
    total = gu + hi + en
    if total < 2:
        return "unknown"
    shares = {"gu": gu / total, "hi": hi / total, "en": en / total}
    top = max(shares, key=shares.get)
    return top if shares[top] >= 0.8 else "mixed"


def dominant(text: str, default: str) -> str:
    """The language of a reply by its script (the prompt makes the LLM write each reply in one script); default when it has no letters."""
    counts = {"gu": len(_GU.findall(text)), "hi": len(_HI.findall(text)), "en": len(_EN.findall(text))}
    top = max(counts, key=counts.get)
    return top if counts[top] else default


def mix_summary(utterances: list[str]) -> dict:
    """Per-call language stats: counts per label and how many times the language switched."""
    labels = [detect(u) for u in utterances]
    labels = [label for label in labels if label != "unknown"]
    counts: dict[str, int] = {}
    for label in labels:
        counts[label] = counts.get(label, 0) + 1
    switches = sum(1 for a, b in zip(labels, labels[1:]) if a != b)
    return {"counts": counts, "switches": switches}
