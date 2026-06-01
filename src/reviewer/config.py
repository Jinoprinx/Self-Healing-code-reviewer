"""Centralized configuration management using pydantic-settings."""

from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING

from functools import lru_cache
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

if TYPE_CHECKING:
    pass


class AppMode(str, Enum):
    """Application running mode."""
    PRODUCTION = "production"
    DEMO = "demo"


class LLMProvider(str, Enum):
    """Supported LLM providers."""
    ANTHROPIC = "anthropic"
    OPENAI = "openai"


class Settings(BaseSettings):
    """Root application settings."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        case_sensitive=False,
    )

    # Core Application Configuration
    app_mode: AppMode = Field(
        default=AppMode.DEMO,
        description="Application mode: 'production' or 'demo'",
    )
    debug: bool = Field(default=False, description="Enable debug mode")
    log_level: str = Field(default="INFO", description="Logging level")

    # DB & Storage Settings
    database_url: str = Field(
        default="sqlite+aiosqlite:///./reviewer_demo.db",
        description="Database connection URL",
    )
    chroma_path: str = Field(
        default="./chroma_data",
        description="Path to store Chroma Vector database files",
    )

    # GitHub Credentials
    github_token: SecretStr = Field(
        default=SecretStr(""),
        description="GitHub personal access token or App token",
    )
    github_webhook_secret: SecretStr = Field(
        default=SecretStr(""),
        description="Secret key to verify GitHub webhook payloads",
    )

    # LLM Settings
    llm_primary_provider: LLMProvider = Field(
        default=LLMProvider.ANTHROPIC,
        description="Primary LLM provider",
    )
    llm_fallback_provider: LLMProvider = Field(
        default=LLMProvider.OPENAI,
        description="Fallback LLM provider if primary fails",
    )
    anthropic_api_key: SecretStr = Field(
        default=SecretStr(""),
        description="Anthropic API key",
    )
    openai_api_key: SecretStr = Field(
        default=SecretStr(""),
        description="OpenAI API key",
    )

    # FastAPI Server configuration
    api_host: str = Field(default="0.0.0.0", description="API server host")
    api_port: int = Field(default=8001, description="API server port")

    @property
    def is_demo(self) -> bool:
        """Check if running in demo mode."""
        return self.app_mode == AppMode.DEMO

    @property
    def is_production(self) -> bool:
        """Check if running in production mode."""
        return self.app_mode == AppMode.PRODUCTION


@lru_cache
def get_settings() -> Settings:
    """Factory function for settings (supports lazy loading and test overrides)."""
    return Settings()
