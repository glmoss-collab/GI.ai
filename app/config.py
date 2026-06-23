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

    # file | secret
    pricebook_source: str = "file"
    pricebook_path: str = "pricebooks/example.pricebook.json"
    pricebook_secret: str = ""

    anthropic_api_key: str = ""
    extract_model: str = "claude-sonnet-4-6"
    extract_timeout_s: int = 60


settings = Settings()
