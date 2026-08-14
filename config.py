from __future__ import annotations

import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


def _float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Config:
    telegram_bot_token: str
    aitunnel_base_url: str
    db_path: str
    prices_url: str
    price_sync_hours: int
    benchmark_sync_hours: int
    cache_mode: str
    cache_ttl: str
    output_token_factor: float
    classifier_model: str | None
    classifier_confidence: float
    arena_api_url: str
    hf_leaderboard_url: str
    log_level: str
    private_mode: bool
    allowed_users: tuple[int, ...]
    obsidian_base_url: str
    obsidian_api_key: str
    obsidian_verify_tls: bool
    obsidian_tasks_root: str
    obsidian_notes_root: str
    obsidian_health_root: str
    require_obsidian: bool
    timezone: str
    reminder_poll_seconds: int
    obsidian_calendar_root: str
    default_reminder_minutes: int

    @classmethod
    def from_env(cls) -> "Config":
        allowed = []
        for part in os.getenv("ALLOWED_USERS", "").split(","):
            try:
                if part.strip():
                    allowed.append(int(part.strip()))
            except ValueError:
                continue
        return cls(
            telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
            aitunnel_base_url=os.getenv("AITUNNEL_BASE_URL", "https://api.aitunnel.ru").rstrip("/"),
            db_path=os.getenv("DB_PATH", "./data/runtime.sqlite3"),
            prices_url=os.getenv("PRICES_URL", "https://aitunnel.ru/models"),
            price_sync_hours=max(1, _int("PRICE_SYNC_HOURS", 8)),
            benchmark_sync_hours=max(1, _int("BENCHMARK_SYNC_HOURS", 24)),
            cache_mode=os.getenv("AITUNNEL_CACHE_MODE", "auto"),
            cache_ttl=os.getenv("AITUNNEL_CACHE_TTL", "1h"),
            output_token_factor=max(0.1, _float("OUTPUT_TOKEN_FACTOR", 1.2)),
            classifier_model=os.getenv("CLASSIFIER_MODEL") or None,
            classifier_confidence=min(0.99, max(0.5, _float("DEFAULT_CLASSIFIER_CONFIDENCE", 0.65))),
            arena_api_url=os.getenv("ARENA_API_URL", "https://api.wulong.dev/arena-ai-leaderboards/v1/leaderboard"),
            hf_leaderboard_url=os.getenv("HF_LEADERBOARD_URL", "https://huggingface.co/api/spaces/open-llm-leaderboard"),
            log_level=os.getenv("LOG_LEVEL", "INFO"),
            private_mode=_bool("PRIVATE_MODE", True),
            allowed_users=tuple(allowed),
            obsidian_base_url=os.getenv("OBSIDIAN_BASE_URL", "https://127.0.0.1:27124").rstrip("/"),
            obsidian_api_key=os.getenv("OBSIDIAN_API_KEY", ""),
            obsidian_verify_tls=_bool("OBSIDIAN_VERIFY_TLS", False),
            obsidian_tasks_root=os.getenv("OBSIDIAN_TASKS_ROOT", "Tasks"),
            obsidian_notes_root=os.getenv("OBSIDIAN_NOTES_ROOT", "Notes"),
            obsidian_health_root=os.getenv("OBSIDIAN_HEALTH_ROOT", "Health/daily"),
            require_obsidian=_bool("REQUIRE_OBSIDIAN", False),
            timezone=os.getenv("TIMEZONE", "Europe/Berlin"),
            reminder_poll_seconds=max(10, _int("REMINDER_POLL_SECONDS", 20)),
            obsidian_calendar_root=os.getenv("OBSIDIAN_CALENDAR_ROOT", "Calendar"),
            default_reminder_minutes=max(0, _int("DEFAULT_REMINDER_MINUTES", 10)),
        )
