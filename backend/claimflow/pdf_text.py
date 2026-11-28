"""PDF -> plain text.

We extract text locally instead of sending the PDF file to the model. That lets us redact
personal data *before* anything leaves our infrastructure, and makes evidence checking possible
(we have the exact text the model saw). Trade-off: scanned PDFs (images) contain no text layer and
would need OCR - the pipeline detects this and routes the claim to manual review.
"""

from __future__ import annotations

import io
import re

from pypdf import PdfReader
from pypdf.errors import PdfReadError


class PdfTextError(ValueError):
    pass


MIN_TEXT_CHARS = 40  # below this we assume a scan without a text layer


def extract_text(pdf_bytes: bytes, max_pages: int = 30) -> str:
    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
    except (PdfReadError, ValueError) as exc:  # corrupt or not a PDF
        raise PdfTextError(f"Súbor PDF sa nedá prečítať: {exc}") from exc

    if reader.is_encrypted:
        raise PdfTextError("Zašifrované PDF nie je podporované.")

    pages = [page.extract_text() or "" for page in reader.pages[:max_pages]]
    text = normalise_whitespace("\n".join(pages))
    if len(text) < MIN_TEXT_CHARS:
        raise PdfTextError("PDF nemá textovú vrstvu (pravdepodobne sken), treba OCR.")
    return text


def normalise_whitespace(text: str) -> str:
    text = text.replace(" ", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
