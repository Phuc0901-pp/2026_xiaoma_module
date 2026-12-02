"""ISO/IEC 27001 compliant configuration management using Pydantic v2 SecretStr."""

from __future__ import annotations

import os
from typing import Literal
from urllib.parse import quote_plus, urlparse

from pydantic import AliasChoices, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class BridgeSettings(BaseSettings):
    """Configuration for the Xiaoma IoT integration bridge.

    Secrets are wrapped in SecretStr and all upstream URLs must use HTTPS
    targeting the configured allowed host suffix (.xiaomaiot.com).
    """

    model_config = SettingsConfigDict(
        env_prefix="XIAOMA_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    mode: Literal["demo", "live"] = "demo"
    read_only_mode: bool = True

    base_url: str = "https://backend-zs.farmapi.xiaomaiot.com"
    allowed_host_suffix: str = ".xiaomaiot.com"

    appid: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices("XIAOMA_APPID", "XIAOMA_APP_ID", "appid"),
    )
    app_key: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices("XIAOMA_APP_KEY", "XIAOMA_KEY", "app_key"),
    )

    token_ttl_sec: int = Field(default=604800, ge=60, le=2592000)
    token_refresh_margin_sec: int = Field(default=3600, ge=10, le=86400)

    server_timezone: str = "Asia/Shanghai"
    local_timezone: str = "Asia/Ho_Chi_Minh"
    coord_system: Literal["wgs84", "gcj02"] = "wgs84"

    inbound_api_key: SecretStr = SecretStr("dev-bridge-api-key-change-me")
    webhook_secret: SecretStr = SecretStr("dev-webhook-secret-change-me")
    webhook_url: str = ""

    sync_interval_sec: float = Field(default=15.0, ge=0.5, le=3600.0)
    request_timeout_sec: float = Field(default=15.0, ge=1.0, le=120.0)
    max_retries: int = Field(default=3, ge=0, le=10)
    circuit_failure_threshold: int = Field(default=5, ge=1, le=50)
    circuit_recovery_sec: float = Field(default=30.0, ge=1.0, le=600.0)
    rate_limit_rps: float = Field(default=3.0, gt=0.0, le=500.0)
    rate_limit_burst: int = Field(default=10, ge=1, le=1000)
    staleness_threshold_sec: int = Field(default=3600, ge=60, le=604800)

    sqlite_path: str = ":memory:"
    database_url: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices("database_url", "XIAOMA_DATABASE_URL", "DATABASE_URL"),
    )
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # ISO 27001 AEAD at-rest encryption key for SQLite/Postgres outbox payloads
    encryption_key: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices("encryption_key", "XIAOMA_ENCRYPTION_KEY", "BRIDGE_ENCRYPTION_KEY"),
    )

    @field_validator("base_url")
    @classmethod
    def _validate_https_url(cls, value: str) -> str:
        parsed = urlparse(value.strip())
        if parsed.scheme.lower() != "https":
            raise ValueError(f"Upstream URL must use https:// scheme, got: {value!r}")
        if not parsed.netloc:
            raise ValueError(f"Upstream URL missing host: {value!r}")
        return value.rstrip("/")

    @field_validator("webhook_url")
    @classmethod
    def _validate_webhook_url(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            return ""
        parsed = urlparse(cleaned)
        if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
            raise ValueError(f"Invalid webhook_url: {value!r}")
        return cleaned

    @model_validator(mode="after")
    def _validate_live_credentials_and_hosts(self) -> "BridgeSettings":
        suffix = self.allowed_host_suffix.lower().lstrip("*")
        host = (urlparse(self.base_url).hostname or "").lower()
        if suffix and not (host == suffix.lstrip(".") or host.endswith(suffix)):
            raise ValueError(
                f"base_url host {host!r} is not under allowed suffix {self.allowed_host_suffix!r}"
            )

        if self.mode == "live":
            has_appid = bool(self.appid.get_secret_value().strip())
            has_key = bool(self.app_key.get_secret_value().strip())
            if not (has_appid and has_key):
                raise ValueError(
                    "Live mode requires XIAOMA_APPID and XIAOMA_APP_KEY credentials"
                )
        return self

    def resolved_database_url(self) -> str:
        explicit = self.database_url.get_secret_value().strip()
        if explicit:
            return explicit
        pg_host = os.getenv("POSTGRES_HOST", "").strip()
        pg_pass = os.getenv("POSTGRES_PASSWORD", "")
        if pg_host and pg_pass:
            pg_port = os.getenv("POSTGRES_PORT", "5432").strip() or "5432"
            pg_user = os.getenv("POSTGRES_USER", "agtech_admin").strip() or "agtech_admin"
            pg_db = os.getenv("POSTGRES_DB", "XiaomaAgtech_db").strip() or "XiaomaAgtech_db"
            return (
                f"postgresql://{quote_plus(pg_user)}:{quote_plus(pg_pass)}"
                f"@{pg_host}:{pg_port}/{quote_plus(pg_db)}"
            )
        return ""

    def __repr__(self) -> str:
        return (
            f"BridgeSettings(mode={self.mode!r}, read_only_mode={self.read_only_mode!r}, "
            f"base_url={self.base_url!r}, appid='**********', app_key='**********', "
            f"encryption_key='**********', inbound_api_key='**********', "
            f"webhook_secret='**********', database_url='**********')"
        )

    def __str__(self) -> str:
        return self.__repr__()
