"""Environment-driven configuration. Never hardcode credentials here."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env(name: str, default: str | None = None) -> str | None:
    return os.environ.get(name, default)


@dataclass(frozen=True)
class SalesforceConfig:
    username: str | None = field(default_factory=lambda: _env("SF_USERNAME"))
    password: str | None = field(default_factory=lambda: _env("SF_PASSWORD"))
    security_token: str | None = field(default_factory=lambda: _env("SF_SECURITY_TOKEN"))
    domain: str = field(default_factory=lambda: _env("SF_DOMAIN", "login"))

    @property
    def is_configured(self) -> bool:
        return bool(self.username and self.password and self.security_token)


@dataclass(frozen=True)
class ApolloConfig:
    api_key: str | None = field(default_factory=lambda: _env("APOLLO_API_KEY"))
    base_url: str = field(default_factory=lambda: _env("APOLLO_BASE_URL", "https://api.apollo.io/v1"))

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)


@dataclass(frozen=True)
class AnthropicConfig:
    api_key: str | None = field(default_factory=lambda: _env("ANTHROPIC_API_KEY"))
    model: str = field(default_factory=lambda: _env("ANTHROPIC_MODEL", "claude-sonnet-5"))

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)


@dataclass(frozen=True)
class Settings:
    salesforce: SalesforceConfig = field(default_factory=SalesforceConfig)
    apollo: ApolloConfig = field(default_factory=ApolloConfig)
    anthropic: AnthropicConfig = field(default_factory=AnthropicConfig)


def load_settings() -> Settings:
    return Settings()
