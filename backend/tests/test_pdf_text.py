import io

import pytest
from pypdf import PdfWriter

from claimflow.pdf_text import PdfTextError, extract_text


# The message becomes the routing reason the claims handler reads, so it is Slovak.
def test_scan_without_text_layer_is_explained_in_slovak():
    writer = PdfWriter()
    writer.add_blank_page(width=595, height=842)
    buf = io.BytesIO()
    writer.write(buf)

    with pytest.raises(PdfTextError, match="nemá textovú vrstvu"):
        extract_text(buf.getvalue())


def test_unreadable_pdf_is_explained_in_slovak():
    with pytest.raises(PdfTextError, match="^Súbor PDF sa nedá prečítať"):
        extract_text(b"%PDF-1.4 broken")
