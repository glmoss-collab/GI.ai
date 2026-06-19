"""Secret Manager access — used to load the production pricebook."""

from google.cloud import secretmanager

from ..config import settings


def access(secret_name: str, version: str = "latest") -> str:
    client = secretmanager.SecretManagerServiceClient()
    name = f"projects/{settings.gcp_project}/secrets/{secret_name}/versions/{version}"
    resp = client.access_secret_version(request={"name": name})
    return resp.payload.data.decode("utf-8")
