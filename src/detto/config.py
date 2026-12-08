"""Application configuration via environment variables."""

from urllib.parse import urlsplit

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    log_level: str = "INFO"
    log_format: str = "json"
    host: str = "0.0.0.0"
    port: int = 8000

    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/detto"

    # Browser sign-in (Auth0 OIDC, after accanto). Only verified emails in
    # OIDC_ALLOWED_EMAILS (a JSON list) are admitted; each gets their own User.
    browser_origin: str = ""
    browser_csrf_secret: SecretStr = SecretStr("")
    oidc_issuer: str = ""
    oidc_client_id: str = ""
    oidc_client_secret: SecretStr = SecretStr("")
    oidc_allowed_emails: list[str] = []
    session_hours: int = 24 * 30

    # The editor (pydantic-ai on OpenRouter). One operator key: Detto has one
    # author. EDITOR_MODEL=stub is a deterministic stand-in for tests and local
    # work; it is refused on a public origin. Empty turns the editor off.
    editor_model: str = ""
    openrouter_api_key: SecretStr = SecretStr("")
    editor_timeout: float = 120

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    @field_validator("oidc_allowed_emails")
    @classmethod
    def _normalize_emails(cls, emails: list[str]) -> list[str]:
        return [email.strip().casefold() for email in emails if email.strip()]

    def email_allowed(self, email: object) -> bool:
        """Whether ``email`` is on the allowlist. Email case never matters."""
        return (
            isinstance(email, str)
            and email.strip().casefold() in self.oidc_allowed_emails
        )

    @property
    def is_production(self) -> bool:
        """A public HTTPS origin: API docs off, secure cookies required."""
        url = urlsplit(self.browser_origin)
        return url.scheme == "https" and url.hostname not in {"localhost", "127.0.0.1"}


settings = Settings()
