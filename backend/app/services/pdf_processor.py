import io
import logging
from typing import Any

import pymupdf as fitz
from PIL import Image
import pytesseract
import tiktoken

logger = logging.getLogger(__name__)


def extract_pages_from_pdf(file_path: str) -> list[dict[str, Any]]:
    """
    Extracts text per 1-indexed page using fitz (PyMuPDF).
    If page text is shorter than 40 chars, renders as PNG and attempts OCR via pytesseract.
    """
    pages: list[dict[str, Any]] = []
    doc = fitz.open(file_path)
    try:
        for page_idx in range(len(doc)):
            page_num = page_idx + 1
            page = doc[page_idx]
            text = page.get_text("text").strip()
            ocr_used = False

            if len(text) < 40:
                try:
                    pix = page.get_pixmap(dpi=200)
                    img = Image.open(io.BytesIO(pix.tobytes("png")))
                    ocr_text = pytesseract.image_to_string(img).strip()
                    if ocr_text:
                        text = ocr_text
                        ocr_used = True
                except Exception as exc:
                    logger.warning(
                        "OCR failed or Tesseract is not installed on page %s: %s",
                        page_num,
                        exc,
                    )

            pages.append(
                {
                    "page_number": page_num,
                    "text": text,
                    "ocr_used": ocr_used,
                }
            )
    finally:
        doc.close()
    return pages


def chunk_pages(
    pages: list[dict[str, Any]], chunk_size: int = 500, overlap: int = 80
) -> list[dict[str, Any]]:
    """
    Splits each page's text into overlapping token chunks using tiktoken (cl100k_base).
    Preserves page_number, chunk_index (sequential across the whole paper), and content.
    """
    enc = tiktoken.get_encoding("cl100k_base")
    chunks: list[dict[str, Any]] = []
    current_chunk_idx = 0

    for p in pages:
        page_num = p["page_number"]
        text = p.get("text", "").strip()
        if not text:
            continue

        tokens = enc.encode(text)
        if not tokens:
            continue

        if len(tokens) <= chunk_size:
            chunks.append(
                {
                    "page_number": page_num,
                    "chunk_index": current_chunk_idx,
                    "content": text,
                }
            )
            current_chunk_idx += 1
        else:
            start = 0
            while start < len(tokens):
                end = min(start + chunk_size, len(tokens))
                chunk_tokens = tokens[start:end]
                chunk_text = enc.decode(chunk_tokens).strip()
                if chunk_text:
                    chunks.append(
                        {
                            "page_number": page_num,
                            "chunk_index": current_chunk_idx,
                            "content": chunk_text,
                        }
                    )
                    current_chunk_idx += 1
                if end == len(tokens):
                    break
                start += chunk_size - overlap

    return chunks
