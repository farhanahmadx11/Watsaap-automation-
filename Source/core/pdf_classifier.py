"""Tally document classifier with specific document headings taking priority."""
import re

KEYWORDS = {
    "CREDIT_NOTE": (r"credit\s+note", r"credit\s+memo", r"cr\.?\s*note"),
    "STATEMENT": (r"statement\s+of\s+account", r"party\s+ledger", r"ledger\s+statement", r"account\s+statement", r"ledger\s+account"),
    "INVOICE": (r"tax\s+invoice", r"invoice", r"bill\s+of\s+supply")
}

def classify_document(text: str) -> tuple[str, float]:
    sample = (text or "")[:30000].lower()
    # Tally ledger exports may contain historical Tax Invoice rows; the actual
    # document heading "Ledger Account" must win over those transaction rows.
    if re.search(r"\bledger\s+account\b", sample[:5000]):
        return "STATEMENT", 0.98
    scores = {kind: sum(1 for pattern in patterns if re.search(pattern, sample)) for kind, patterns in KEYWORDS.items()}
    best = max(scores, key=scores.get)
    if scores[best] == 0:
        return "UNKNOWN", 0.0
    confidence = min(0.98, 0.65 + 0.15 * (scores[best] - 1))
    return best, confidence
