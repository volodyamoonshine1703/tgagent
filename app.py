from __future__ import annotations

import asyncio
import logging

from telegram.ext import Application, CallbackQueryHandler, CommandHandler, MessageHandler, filters

from aitunnel.client import AiTunnelClient
from bot.handlers import (
    callback, clear, models, presets, route_command, settings, start, stats,
    text_message, revoke_key, task_command, taskat_command, note_command, health_command, schedule_command, remind_command, upcoming_command,
    vault_command, help_command, document_message,
)
from config import Config
from db.database import Database
from services.benchmarks import BenchmarkSyncService
from services.prices import PriceSyncService
from scheduler import ReminderScheduler

log = logging.getLogger(__name__)


def _public_price_client(cfg: Config) -> AiTunnelClient:
    # Empty key is acceptable for the public HTML fallback; API-backed sync happens
    # after the user supplies and validates their own key.
    return AiTunnelClient(cfg.aitunnel_base_url, "", timeout=30)


async def background_sync(app: Application):
    cfg: Config = app.bot_data["config"]
    db: Database = app.bot_data["db"]
    price_service = PriceSyncService(_public_price_client(cfg), db, cfg.prices_url)
    benchmark_service = BenchmarkSyncService(db, cfg.arena_api_url, cfg.hf_leaderboard_url)
    while True:
        try:
            # This path intentionally uses public pricing HTML only.
            await price_service.sync_html_only()
            await benchmark_service.sync()
        except Exception:
            log.exception("background sync failed")
        await asyncio.sleep(min(cfg.price_sync_hours, cfg.benchmark_sync_hours) * 3600)


async def post_init(app: Application):
    app.bot_data["sync_task"] = asyncio.create_task(background_sync(app))
    cfg = app.bot_data["config"]
    scheduler = ReminderScheduler(app.bot_data["db"], app.bot, cfg.timezone, cfg.reminder_poll_seconds)
    app.bot_data["reminder_scheduler"] = scheduler
    app.bot_data["reminder_task"] = asyncio.create_task(scheduler.run())


async def post_shutdown(app: Application):
    for key in ("sync_task", "reminder_task"):
        task = app.bot_data.get(key)
        if task:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass


def build_application(cfg: Config) -> Application:
    if not cfg.telegram_bot_token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is required")

    db = Database(cfg.db_path)
    app = (
        Application.builder()
        .token(cfg.telegram_bot_token)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )
    app.bot_data.update({"config": cfg, "db": db})
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("clear", clear))
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(CommandHandler("presets", presets))
    app.add_handler(CommandHandler("settings", settings))
    app.add_handler(CommandHandler("models", models))
    app.add_handler(CommandHandler("route", route_command))
    app.add_handler(CommandHandler("revoke_key", revoke_key))
    app.add_handler(CommandHandler("task", task_command))
    app.add_handler(CommandHandler("taskat", taskat_command))
    app.add_handler(CommandHandler("schedule", schedule_command))
    app.add_handler(CommandHandler("remind", remind_command))
    app.add_handler(CommandHandler("upcoming", upcoming_command))
    app.add_handler(CommandHandler("note", note_command))
    app.add_handler(CommandHandler("health", health_command))
    app.add_handler(CommandHandler("vault", vault_command))
    app.add_handler(CallbackQueryHandler(callback))
    app.add_handler(MessageHandler(filters.Document.ALL, document_message))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_message))
    return app


def main():
    cfg = Config.from_env()
    logging.basicConfig(
        level=getattr(logging, cfg.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    build_application(cfg).run_polling(close_loop=False)


if __name__ == "__main__":
    main()
