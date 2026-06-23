"""Google Cloud Storage helpers. Uploads are private; access is via signed URL."""

from datetime import timedelta

from google.cloud import storage

from ..config import settings

_client: storage.Client | None = None


def _c() -> storage.Client:
    global _client
    if _client is None:
        _client = storage.Client(project=settings.gcp_project or None)
    return _client


def signed_upload_url(object_path: str, content_type: str) -> str:
    blob = _c().bucket(settings.uploads_bucket).blob(object_path)
    return blob.generate_signed_url(
        version="v4",
        expiration=timedelta(minutes=15),
        method="PUT",
        content_type=content_type,
    )


def upload_bytes(bucket: str, object_path: str, data: bytes, content_type: str) -> None:
    """Write a rendered artifact (e.g. a quote PDF/XLSX) to a private bucket."""
    _c().bucket(bucket).blob(object_path).upload_from_string(data, content_type=content_type)


def signed_download_url(bucket: str, object_path: str, *, minutes: int = 60) -> str:
    """Time-limited GET link for a private object."""
    blob = _c().bucket(bucket).blob(object_path)
    return blob.generate_signed_url(
        version="v4",
        expiration=timedelta(minutes=minutes),
        method="GET",
    )
