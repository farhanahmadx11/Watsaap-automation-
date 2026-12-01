"""Safe text extraction for text-based PDFs. OCR is intentionally deferred."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path

@dataclass
class PDFReadResult:
    path: str
    text: str
    page_count: int
    is_scanned_or_image_only: bool
    warning: str = ""

def read_pdf(path: str | Path) -> PDFReadResult:
    file_path = Path(path)
    if file_path.suffix.lower() != ".pdf":
        raise ValueError("Only PDF files are supported")
    if not file_path.is_file():
        raise FileNotFoundError(str(file_path))
    if file_path.stat().st_size == 0:
        raise ValueError("PDF file is empty")
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(file_path), strict=False)
        if reader.is_encrypted:
            try:
                unlocked = reader.decrypt("")
            except Exception:
                unlocked = 0
            if not unlocked:
                raise ValueError("PDF is password-protected or encrypted")
        page_texts = []
        for page in reader.pages:
            try:
                page_texts.append(page.extract_text(extraction_mode="layout") or "")
            except TypeError:  # compatibility with pypdf versions without extraction_mode
                page_texts.append(page.extract_text() or "")
            except Exception:
                page_texts.append("")
        text = "\n\n".join(page_texts)
        normalized_len = len("".join(text.split()))
        image_only = normalized_len < 35
        warning = "Scanned/image-only PDF: OCR is not enabled in Phase 2." if image_only else ""
        return PDFReadResult(str(file_path), text, len(reader.pages), image_only, warning)
    except ValueError:
        raise
    except Exception as exc:
        raise RuntimeError(f"Could not read PDF: {exc}") from exc
