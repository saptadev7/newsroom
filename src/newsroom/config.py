"""Typed configuration. Nothing reads os.environ directly except this module."""

from __future__ import annotations

import os
import socket
from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration, loaded from the environment or a local .env."""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", case_sensitive=False
    )

    database_url: str = ""

    gemini_api_key: str = ""
    openrouter_api_key: str = ""
    groq_api_key: str = ""

    # Task to model mapping. Kept as strings so a dead model ID is a config
    # change, never a code change.
    # Verified live on 2026-12-31 with scripts/check_providers.py.
    # Free-tier IDs move; re-run that script before changing these.
    model_writing: str = "gemini-flash-lite-latest"
    model_research: str = "gemini-flash-lite-latest"
    model_classify: str = "gemini-flash-lite-latest"
    model_second_opinion: str = "gemini-flash-lite-latest"
    # Groq serves its own model ids; keeping this separate from the Gemini
    # fallback stops a Gemini id from being sent to Groq as a 404.
    model_groq: str = "openai/gpt-oss-120b"
    model_openrouter_research: str = (
        "z-ai/glm-5.3:free;liquid/lfm-3-1.7b:free;nvidia/nemotron-3.5-super-vl:free;"
        "~recursive/flint-latest:free;openrouter/free"
    )
    model_openrouter_verify: str = (
        "liquid/lfm-3-1.7b:free;nvidia/nemotron-3.5-super-vl:free;"
        "~recursive/flint-latest:free;openrouter/free;z-ai/glm-5.3:free"
    )
    model_openrouter_classify: str = (
        "liquid/lfm-3-1.7b:free;nvidia/nemotron-3.5-super-vl:free;"
        "~recursive/flint-latest:free;openrouter/free;z-ai/glm-5.3:free"
    )

    # blood | playwright | http - see src/newsroom/fetchers.
    fetcher: Literal["blood", "playwright", "http"] = "http"

    agent_reach_daily_cap: int = 20
    # Optional paid reader (https://agent-reach.ai). Empty key = feature off and
    # research uses plain HTTP only.
    agent_reach_api_key: str = ""
    agent_reach_mcp_url: str = "https://agent-reach.ai/mcp/"
    agent_reach_timeout_seconds: int = 90

    # A feed offers everything it has; the newsroom only takes the newest few.
    # Research costs model calls, and a free tier cannot absorb 150 stories.
    max_items_per_source: int = 20
    publish_enabled: bool = True
    publish_provider: str = "telegram"  # telegram | instagram
    # Ticks run every 30 min, but cards only publish once per hour.
    publish_interval_minutes: int = 60

    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    # Ops alerts (stale pipeline, dead jobs) go here, not to the public channel.
    # Leave empty to disable alerting.
    telegram_admin_chat_id: str = ""

    worker_id: str = ""
    job_batch: int = 5
    # The tick runs every 2 hours, so a lease only has to outlive one run.
    job_lease_seconds: int = 1800
    backoff_base_seconds: int = 60
    backoff_max_seconds: int = 3600
    # A quota-exhausted job waits for the next tick's window, not for six hours:
    # the schedule itself is the retry, and a parked job must stay claimable
    # (status 'pending'), never fall out of the queue.
    quota_park_seconds: int = 7200

    @field_validator("database_url")
    @classmethod
    def _strip_quotes(cls, value: str) -> str:
        return value.strip().strip('"').strip("'")

    @field_validator("worker_id")
    @classmethod
    def _default_worker_id(cls, value: str) -> str:
        if value:
            return value
        run = os.environ.get("GITHUB_RUN_ID")
        return f"{socket.gethostname()}-{run}" if run else socket.gethostname()

    def require_database(self) -> str:
        if not self.database_url:
            raise RuntimeError(
                "DATABASE_URL is not set. For local work copy .env.example to .env and "
                "paste the Neon connection string; in CI it comes from Actions secrets."
            )
        return self.database_url


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
