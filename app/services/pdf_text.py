"""
PDF -> text via poppler's pdftotext (installed in the Docker image). We shell out
to the CLI rather than bind a library so extraction matches the proven toolchain,
and so a malformed PDF kills a subprocess, never the worker. A scanned/image-only
PDF yields no text — we surface that loudly instead of feeding the model an empty
document and getting an empty takeoff back.
"""

import logging
import subprocess

log = logging.getLogger("estimate-api.pdf")


class PdfExtractionError(RuntimeError):
    """Raised when a PDF cannot be turned into usable text."""


def pdf_bytes_to_text(data: bytes, *, timeout: int = 60) -> str:
    if not data:
        raise PdfExtractionError("empty PDF payload")

    try:
        proc = subprocess.run(
            # read PDF from stdin ("-"), write text to stdout ("-"); -layout keeps
            # tabular spec/schedule structure that a takeoff depends on.
            ["pdftotext", "-layout", "-q", "-", "-"],
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=True,
        )
    except FileNotFoundError as exc:
        raise PdfExtractionError(
            "pdftotext not found — install poppler-utils (it ships in the image)"
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise PdfExtractionError(f"pdftotext timed out after {timeout}s") from exc
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or b"").decode("utf-8", errors="replace").strip()[:200]
        raise PdfExtractionError(f"pdftotext failed: {detail or 'unknown error'}") from exc

    text = proc.stdout.decode("utf-8", errors="replace").strip()
    if not text:
        raise PdfExtractionError(
            "no extractable text (likely a scanned/image-only PDF — needs OCR)"
        )
    return text
