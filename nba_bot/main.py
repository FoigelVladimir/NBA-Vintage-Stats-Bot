"""Main application entry point for the NBA Stats Telegram Bot."""
import asyncio
import logging
import sys
from pathlib import Path

# Ensure UTF-8 output on Windows consoles
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from bot.config import config
from bot.database import db_writer
from bot.database.repositories.player import PlayerRepository
from bot.database.session import async_session_maker, engine, get_session, init_db, write_engine
from bot.handlers.common import player_search_service, router as common_router
from bot.loader import bot, dp
from bot.middlewares.db import DatabaseSessionMiddleware
from bot.middlewares.validation import InputValidationMiddleware
from bot.middlewares.throttling import ThrottlingMiddleware
from bot.middlewares.data_status import DataStatusMiddleware
from bot.services.live_daemon import live_daemon
from bot.services.nba_api_adapter import NBAApiAdapter
from bot.services.local_stats_provider import LocalStatsProvider
from bot.services.background_sync import BackgroundSyncWorker
from bot.services.sync_sources import source_handlers
from bot.services.durable_live_scheduler import DurableLiveScheduler


from bot.database.repositories.archive import ArchiveRepository
from bot.database.repositories.league_context_repository import LeagueContextRepository
from bot.database.seed_archive_data import HISTORICAL_SEASONS


def configure_stats_provider(provider: NBAApiAdapter) -> BackgroundSyncWorker:
    """Source adapter belongs to the worker; every screen receives a local provider."""
    from bot.handlers.archive import set_archive_stats_provider
    from bot.handlers.compare import set_stats_provider as set_compare_stats_provider
    from bot.handlers.player import set_stats_provider as set_player_stats_provider
    from bot.handlers.scoreboard import set_scoreboard_stats_provider
    from bot.handlers.team import set_team_stats_provider

    worker = BackgroundSyncWorker(source_handlers(provider, session_factory=get_session), concurrency=2,
        live_operations=frozenset({"get_scoreboard", "get_game_box_score"}))
    local = LocalStatsProvider(notify=worker.notify)
    set_archive_stats_provider(local)
    set_compare_stats_provider(local)
    set_player_stats_provider(local)
    set_scoreboard_stats_provider(local)
    set_team_stats_provider(local)
    live_daemon.stats_provider = local
    live_daemon.sync_scheduler = DurableLiveScheduler(local, live_daemon)
    return worker


async def on_startup() -> None:
    """Execute startup procedures: initialize DB schema and pre-populate search cache."""
    logging.info("Initializing database schema...")
    await init_db()

    # Start the single-writer queue BEFORE any writes happen
    db_writer.start()
    logging.info("AsyncDatabaseWriter started.")

    logging.info("Checking and seeding historical NBA seasons archive...")
    async with get_session() as session:
        archive_repo = ArchiveRepository(session)
        await archive_repo.bulk_upsert(HISTORICAL_SEASONS, preserve_existing=True)
        logging.info(f"Historical seasons archive synchronized: {len(HISTORICAL_SEASONS)} records present.")

    logging.info("Pre-warming league context cache...")
    async with get_session() as session:
        league_context_repo = LeagueContextRepository(session)
        prewarmed = await league_context_repo.prewarm_cache()
        logging.info(f"Successfully pre-warmed {prewarmed} league contexts into memory cache.")

    logging.info("Pre-loading players into PlayerSearchService memory cache...")
    async with get_session() as session:
        player_repo = PlayerRepository(session)
        count = await player_search_service.load_from_repository(player_repo)
    logging.info(f"Successfully loaded {count} players into search memory cache.")


async def main() -> None:
    """Run bot polling with registered middlewares and routers."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - [%(levelname)s] - %(name)s - %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)]
    )

    logging.info("Starting NBA Stats Telegram Bot...")

    if "PLACEHOLDER" in config.bot_token or not config.bot_token:
        logging.warning("⚠️ BOT_TOKEN is not configured. Set your real token in .env")

    # One admission window shared by messages/buttons, outside database middleware.
    throttle = ThrottlingMiddleware(max_clicks=config.requests_per_second,
        per_minute=config.requests_per_minute, per_user_concurrency=config.handlers_per_user,
        global_concurrency=config.handlers_per_process, jobs_per_minute=config.user_jobs_per_minute,
        max_keys=config.rate_limit_max_keys)
    dp.message.outer_middleware(throttle)
    dp.callback_query.outer_middleware(throttle)

    dp.callback_query.outer_middleware(InputValidationMiddleware())

    # Register Middlewares (Dependency Injection)
    db_middleware = DatabaseSessionMiddleware(async_session_maker)
    dp.message.middleware(db_middleware)
    dp.callback_query.middleware(db_middleware)

    # Register Routers
    from bot.handlers import (
        archive_router,
        common_router,
        compare_router,
        glossary_router,
        player_router,
        scoreboard_router,
        team_router,
    )
    dp.include_router(compare_router)
    dp.include_router(player_router)
    dp.include_router(team_router)
    dp.include_router(scoreboard_router)
    dp.include_router(archive_router)
    dp.include_router(glossary_router)
    dp.include_router(common_router)

    sync_worker = None
    source_adapter = NBAApiAdapter()
    bot.session.middleware(DataStatusMiddleware())
    try:
        # Include startup in the cleanup boundary: a failed preload must not leak workers.
        await on_startup()
        sync_worker = configure_stats_provider(source_adapter)
        sync_worker.start()
        live_daemon.start()

        for attempt in range(1, 6):
            try:
                await bot.delete_webhook(drop_pending_updates=True)
                break
            except Exception as e:
                if "Unauthorized" in str(e) or "Token is invalid" in str(e):
                    raise
                if attempt < 5:
                    logging.warning(f"Failed to delete webhook on attempt {attempt}/5 ({e}). Retrying in 2s...")
                    await asyncio.sleep(2)
                else:
                    logging.warning("Proceeding to start_polling without delete_webhook due to network timeout.")
        await dp.start_polling(bot)
    except Exception as e:
        if "Unauthorized" in str(e) or "Token is invalid" in str(e):
            logging.error(
                "\n" + "=" * 60 + "\n"
                "❌ ОШИБКА АВТОРИЗАЦИИ TELEGRAM (401 Unauthorized):\n"
                "Telegram API отклонил токен бота.\n\n"
                "👉 ЧТО НУЖНО СДЕЛАТЬ:\n"
                "1. Откройте Telegram и напишите боту @BotFather\n"
                "2. Создайте нового бота (команда /newbot) или скопируйте существующий токен\n"
                "3. Вставьте ваш токен в файл 'nba_bot/.env' в строку:\n"
                "   BOT_TOKEN=ваш_токен_от_BotFather\n"
                "4. Запустите бота повторно!\n"
                + "=" * 60
            )
        else:
            raise
    finally:
        try:
            await live_daemon.shutdown()
            if sync_worker is not None:
                await sync_worker.shutdown()
            await source_adapter.cache.shutdown()
            await db_writer.stop(timeout=30.0)
            logging.info("AsyncDatabaseWriter stopped.")
        finally:
            await asyncio.gather(bot.session.close(), engine.dispose(), write_engine.dispose())


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logging.info("Bot execution terminated.")
