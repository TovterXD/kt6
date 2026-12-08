from typing import Self
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LOCAL_JWT_SECRET = "helpdesk-local-development-key-do-not-publish"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://helpdesk:local-db-password@localhost:5432/helpdesk"
    redis_url: str = "redis://localhost:6379"
    jwt_secret: SecretStr = SecretStr(LOCAL_JWT_SECRET)
    access_token_minutes: int = Field(default=60, gt=0)
    public_origin: str = "http://localhost:8765"
    production: bool = False
    login_window_seconds: int = Field(default=60, gt=0)
    login_identity_limit: int = Field(default=10, gt=0)
    login_ip_limit: int = Field(default=60, gt=0)

    @model_validator(mode="after")
    def validate_deployment(self) -> Self:
        origin = urlsplit(self.public_origin)
        if (
            origin.scheme not in {"http", "https"} or not origin.hostname
            or origin.username is not None or origin.path or origin.query or origin.fragment
            or "*" in self.public_origin
        ):
            raise ValueError("PUBLIC_ORIGIN must be one origin without a trailing slash")
        secret = self.jwt_secret.get_secret_value()
        if len(secret.encode()) < 32:
            raise ValueError("JWT_SECRET must be at least 32 bytes")
        if self.production and (origin.scheme != "https" or secret == LOCAL_JWT_SECRET):
            raise ValueError("Production requires an HTTPS origin and a unique JWT_SECRET")
        return self


settings = Settings()
