"""Environment-driven settings. Nothing here is secret on its own."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    gcp_project: str = ""
    gcp_region: str = "us-east1"

    uploads_bucket: str = ""
    quotes_bucket: str = ""
    bq_dataset: str = "estimating"

    # dev | cloudflare | firebase
    auth_mode: str = "dev"

    # file | secret  — source of GI's DEFAULT pricebook (fallback when a tenant
    # has not uploaded their own)
    pricebook_source: str = "file"
    pricebook_path: str = "pricebooks/example.pricebook.json"
    pricebook_secret: str = ""

    # Where per-tenant uploaded pricebooks live (dev backend). Gitignored — a real
    # uploaded book must never be committed. Prod swaps this for a private GCS bucket.
    tenant_pricebook_dir: str = "pricebooks/tenants"

    anthropic_api_key: str = ""


settings = Settings()
