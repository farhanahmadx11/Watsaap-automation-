"""Phase 2 orchestration. It scans and analyzes only; it never sends or moves PDFs."""
from __future__ import annotations
import hashlib, json
from pathlib import Path
from dataclasses import dataclass
from .pdf_reader import read_pdf
from .pdf_classifier import classify_document
from .number_detector import detect_recipient_numbers

@dataclass
class PDFAnalysis:
    file_name: str
    file_path: str
    file_hash: str
    page_count: int
    document_type: str
    document_confidence: float
    extraction_status: str
    selected_number: str | None
    candidates_json: str
    reason: str
    warning: str = ""

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def analyze_pdf(path: str | Path, own_numbers: list[str] | None = None) -> PDFAnalysis:
    file_path = Path(path)
    try:
        file_hash = sha256_file(file_path)
        read_result = read_pdf(file_path)
        if read_result.is_scanned_or_image_only:
            return PDFAnalysis(file_path.name, str(file_path), file_hash, read_result.page_count,
                "UNKNOWN", 0.0, "OCR_REQUIRED", None, "[]", read_result.warning, read_result.warning)
        doc_type, doc_conf = classify_document(read_result.text)
        detection = detect_recipient_numbers(read_result.text, own_numbers)
        candidates = [candidate.to_dict() for candidate in detection.candidates]
        return PDFAnalysis(file_path.name, str(file_path), file_hash, read_result.page_count,
            doc_type, doc_conf, detection.status, detection.selected_number,
            json.dumps(candidates, ensure_ascii=False), detection.reason, read_result.warning)
    except Exception as exc:
        fallback_hash = "ERROR:" + str(file_path.resolve())
        return PDFAnalysis(file_path.name, str(file_path), fallback_hash, 0, "UNKNOWN", 0.0,
            "READ_ERROR", None, "[]", str(exc))

def scan_pdf_folder(folder: str | Path, own_numbers: list[str] | None = None) -> list[PDFAnalysis]:
    directory = Path(folder)
    if not directory.exists():
        raise FileNotFoundError(f"Input folder does not exist: {directory}")
    if not directory.is_dir():
        raise NotADirectoryError(str(directory))
    results = []
    for path in sorted(directory.iterdir(), key=lambda p: p.name.lower()):
        if path.is_file() and path.suffix.lower() == ".pdf":
            results.append(analyze_pdf(path, own_numbers))
    return results
