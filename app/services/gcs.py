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


def download_bytes(object_path: str) -> bytes:
    """Fetch an uploaded object from the private uploads bucket."""
    blob = _c().bucket(settings.uploads_bucket).blob(object_path)
    return blob.download_as_bytes()
