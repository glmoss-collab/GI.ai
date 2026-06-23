"""pdftotext wrapper: real subprocess is mocked so the suite needs no poppler."""

import subprocess

import pytest

from app.services import pdf_text


class _Proc:
    def __init__(self, stdout=b"", stderr=b""):
        self.stdout = stdout
        self.stderr = stderr


def test_extracts_text(monkeypatch):
    monkeypatch.setattr(pdf_text.subprocess, "run",
                        lambda *a, **k: _Proc(stdout=b"DUCT SCHEDULE\n  fiberglass 1.5in\n"))
    text = pdf_text.pdf_bytes_to_text(b"%PDF-1.7 ...")
    assert "DUCT SCHEDULE" in text


def test_empty_payload_raises():
    with pytest.raises(pdf_text.PdfExtractionError):
        pdf_text.pdf_bytes_to_text(b"")


def test_blank_output_raises(monkeypatch):
    # A scanned/image-only PDF yields whitespace — must fail loud, not return "".
    monkeypatch.setattr(pdf_text.subprocess, "run", lambda *a, **k: _Proc(stdout=b"   \n  "))
    with pytest.raises(pdf_text.PdfExtractionError):
        pdf_text.pdf_bytes_to_text(b"%PDF")


def test_missing_binary_raises(monkeypatch):
    def boom(*a, **k):
        raise FileNotFoundError()
    monkeypatch.setattr(pdf_text.subprocess, "run", boom)
    with pytest.raises(pdf_text.PdfExtractionError):
        pdf_text.pdf_bytes_to_text(b"%PDF")


def test_timeout_raises(monkeypatch):
    def boom(*a, **k):
        raise subprocess.TimeoutExpired(cmd="pdftotext", timeout=60)
    monkeypatch.setattr(pdf_text.subprocess, "run", boom)
    with pytest.raises(pdf_text.PdfExtractionError):
        pdf_text.pdf_bytes_to_text(b"%PDF")


def test_called_process_error_raises(monkeypatch):
    def boom(*a, **k):
        raise subprocess.CalledProcessError(1, "pdftotext", stderr=b"corrupt")
    monkeypatch.setattr(pdf_text.subprocess, "run", boom)
    with pytest.raises(pdf_text.PdfExtractionError):
        pdf_text.pdf_bytes_to_text(b"%PDF")
