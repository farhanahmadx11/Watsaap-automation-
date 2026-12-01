"""Normalize and validate Indian mobile numbers without guessing recipients."""
from __future__ import annotations
import re
from dataclasses import dataclass

# Accept common separators, optional +91/91/0 prefix. Candidate extraction is
# deliberately followed by strict validation and section scoring.
NUMBER_RE = re.compile(r"(?<!\d)(?:(?:\+?91|0091|0)[\s().-]*)?([6-9](?:[\s().-]*\d){9})(?!\d)")

@dataclass(frozen=True)
class NumberResult:
    raw: str
    normalized: str
    valid: bool
    reason: str = ""

def normalize_indian_mobile(raw: str) -> NumberResult:
    digits = re.sub(r"\D", "", raw or "")
    if digits.startswith("0091") and len(digits) == 14:
        digits = digits[4:]
    elif digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    elif digits.startswith("0") and len(digits) == 11:
        digits = digits[1:]
    if len(digits) != 10:
        return NumberResult(raw, "", False, "Expected a 10-digit Indian mobile number")
    if digits[0] not in "6789":
        return NumberResult(raw, "", False, "Indian mobile numbers must start with 6, 7, 8 or 9")
    return NumberResult(raw, digits, True)

def extract_number_candidates(text: str) -> list[NumberResult]:
    found: dict[str, NumberResult] = {}
    for match in NUMBER_RE.finditer(text or ""):
        raw = match.group(0).strip()
        result = normalize_indian_mobile(raw)
        if result.valid:
            found.setdefault(result.normalized, result)
    return list(found.values())
