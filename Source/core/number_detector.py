"""Strict Tally recipient extraction.

Invoice/Credit Note: ONLY the Buyer (Bill to) column's Contact field is read.
Party Ledger/Statement: ONLY the Party Tel. No. field is read.
Consignee and seller/company contact details are never fallback sources.
"""
from __future__ import annotations
import re
from dataclasses import dataclass, asdict
from .number_validator import extract_number_candidates

BUYER_HEADER = re.compile(r"\bBuyer\s*\(\s*Bill\s*to\s*\)", re.I)
CONSIGNEE_HEADER = re.compile(r"\bConsignee\s*\(\s*Ship\s*to\s*\)", re.I)
BUYER_CONTACT = re.compile(r"\bContact\s*:", re.I)
PARTY_TEL = re.compile(r"\bTel\s*\.??\s*No\s*\.?\s*:", re.I)

@dataclass
class RecipientCandidate:
    number: str
    score: int
    confidence: str
    source_section: str
    evidence: str
    def to_dict(self):
        return asdict(self)

@dataclass
class DetectionResult:
    candidates: list[RecipientCandidate]
    selected_number: str | None
    status: str
    reason: str


def _own_set(own_numbers: list[str] | None) -> set[str]:
    own: set[str] = set()
    for value in own_numbers or []:
        digits = re.sub(r"\D", "", str(value))
        if digits.startswith("0091") and len(digits) == 14:
            digits = digits[4:]
        elif digits.startswith("91") and len(digits) == 12:
            digits = digits[2:]
        elif digits.startswith("0") and len(digits) == 11:
            digits = digits[1:]
        if len(digits) == 10 and digits[0] in "6789":
            own.add(digits)
    return own


def _buyer_column_text(text: str) -> tuple[str, bool]:
    """Return only the left Buyer column between Buyer and Consignee headers.

    pypdf layout extraction preserves a large horizontal gap between the two
    Tally columns. The Consignee header's character position is used as the
    column boundary; the right-hand text on every subsequent line is discarded.
    """
    lines = (text or "").replace("\r", "").splitlines()
    for header_index, line in enumerate(lines):
        buyer = BUYER_HEADER.search(line)
        consignee = CONSIGNEE_HEADER.search(line)
        if not buyer:
            continue
        if consignee and consignee.start() > buyer.end():
            boundary = consignee.start()
        else:
            # Some extracted text may put the two headings on separate lines.
            boundary = None
            for later in lines[header_index + 1:header_index + 5]:
                match = CONSIGNEE_HEADER.search(later)
                if match:
                    boundary = match.start()
                    break
            if boundary is None:
                return "", False
        collected = []
        for current in lines[header_index + 1:header_index + 45]:
            # Stop before invoice/credit-note metadata or another major section.
            if re.search(r"\b(?:Invoice\s+No\.|Credit\s+Note\s+No\.|Description\s+of\s+Goods|Amount\s+Chargeable)\b", current, re.I):
                break
            collected.append(current[:boundary])
        return "\n".join(collected), True
    return "", False


def _extract_from_labeled_line(text: str, pattern: re.Pattern, own: set[str], source: str) -> list[RecipientCandidate]:
    found: dict[str, RecipientCandidate] = {}
    for line in (text or "").splitlines():
        match = pattern.search(line)
        if not match:
            continue
        # Only text after the exact field label on this line is eligible.
        value = line[match.end():]
        for item in extract_number_candidates(value):
            if item.normalized in own:
                continue
            found.setdefault(item.normalized, RecipientCandidate(
                number=item.normalized, score=100, confidence="HIGH",
                source_section=source,
                evidence=re.sub(r"\s+", " ", line).strip()[:180]
            ))
    return list(found.values())


def detect_recipient_numbers(text: str, own_numbers: list[str] | None = None) -> DetectionResult:
    own = _own_set(own_numbers)
    raw_text = (text or "").replace("\r", "")

    # Ledger has a uniquely labeled party phone field. Do not inspect the
    # document header, bank details, or any other generic phone number.
    ledger_candidates = _extract_from_labeled_line(raw_text, PARTY_TEL, own, "PARTY TEL. NO.")
    if ledger_candidates:
        candidates = sorted(ledger_candidates, key=lambda item: item.number)
        return DetectionResult(
            candidates, candidates[0].number if len(candidates) == 1 else None,
            "READY_FOR_REVIEW",
            f"{len(candidates)} distinct recipient number(s) extracted only from Party Tel. No.; each is a separate delivery target."
        )

    buyer_text, buyer_section_found = _buyer_column_text(raw_text)
    if buyer_section_found:
        buyer_candidates = _extract_from_labeled_line(buyer_text, BUYER_CONTACT, own, "BUYER CONTACT")
        if buyer_candidates:
            candidates = sorted(buyer_candidates, key=lambda item: item.number)
            return DetectionResult(
                candidates, candidates[0].number if len(candidates) == 1 else None,
                "READY_FOR_REVIEW",
                f"{len(candidates)} distinct recipient number(s) extracted only from the Buyer Contact column; each is a separate delivery target. Consignee and company numbers were ignored."
            )
        return DetectionResult([], None, "NO_RECIPIENT", "Buyer section found, but no valid mobile number was present in Buyer Contact. Consignee Contact and company numbers were not read.")

    return DetectionResult([], None, "NO_RECIPIENT", "No supported Buyer (Bill to) / Consignee two-column section or Party Tel. No. field found. No broad document search was performed; company and consignee numbers are never recipient fallbacks.")
