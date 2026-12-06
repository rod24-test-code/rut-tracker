"""Check an AI-written explanation against the score Python already calculated.

Code computes; AI explains. The model never owns the number.

The model's draft arrives as JSON (JavaScript Object Notation), which Python
reads into a dictionary: named values inside curly braces.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

MAX_TEXT_CHARS = 1200
MISSING_WORDS = ("missing", "unavailable", "not available", "no data")
SCORE_IN_TEXT = re.compile(r"score\D{0,20}(\d{1,3})", re.IGNORECASE)
URL_IN_TEXT = re.compile(r"https?://|www\.", re.IGNORECASE)


@dataclass(frozen=True)
class ScoreResult:
    """What the deterministic scorer produced. This is the source of truth."""

    score: int
    score_version: str
    factors: dict[str, float]
    missing: tuple[str, ...]
    sources: tuple[str, ...]


@dataclass
class CheckResult:
    ok: bool
    errors: list[str] = field(default_factory=list)


def check_explanation(result: ScoreResult, draft: object) -> CheckResult:
    """Return ok=True only if the draft explanation is consistent with `result`."""
    errors: list[str] = []

    if not isinstance(draft, dict):
        return CheckResult(False, ["draft is not a JSON object"])
    text = draft.get("text")
    cited = draft.get("cited_sources")
    if not isinstance(text, str) or not text.strip():
        errors.append("missing explanation text")
        text = ""
    if not isinstance(cited, list):
        errors.append("cited_sources must be a list")
        cited = []

    stated = draft.get("stated_score")
    if stated is not None and stated != result.score:
        errors.append(f"stated_score {stated} does not match calculated {result.score}")

    for match in SCORE_IN_TEXT.finditer(text):
        if int(match.group(1)) != result.score:
            found = match.group(1)
            errors.append(f"text says score {found}, calculated {result.score}")

    if not cited:
        errors.append("explanation cites no sources")
    unapproved = [s for s in cited if s not in result.sources]
    if unapproved:
        errors.append(f"unapproved sources cited: {unapproved}")

    sentences = re.split(r"(?<=[.!?])\s+", text)
    for name in result.missing:
        for sentence in sentences:
            low = sentence.lower()
            if name.lower() in low and not any(w in low for w in MISSING_WORDS):
                errors.append(f"'{name}' is missing but described as if measured")
                break

    if URL_IN_TEXT.search(text):
        errors.append("explanation contains a web address")
    if len(text) > MAX_TEXT_CHARS:
        errors.append("explanation too long")

    return CheckResult(not errors, errors)


def render(result: ScoreResult, draft: object) -> str:
    """The score always comes from Python. The explanation shows only if it passes."""
    header = f"Score: {result.score} (rules {result.score_version})"
    check = check_explanation(result, draft)
    if check.ok and isinstance(draft, dict):
        sources = ", ".join(draft["cited_sources"])
        return f"{header}\n{draft['text']}\nSources: {sources}"
    return f"{header}\nExplanation unavailable."
