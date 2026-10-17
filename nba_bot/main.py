"""Main application entry point for the NBA Stats Telegram Bot."""
# ruff: noqa: E402
# Local package bootstrap must precede application imports when run as a script.
import asyncio
import logging
import sys
from pathlib import Path

# Ensure UTF-8 output on Windows consoles
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError, ValueError):
        pass

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from functools import partial

from bot.config import config
from bot.database import db_writer
from bot.database.repositories.league_context_repository import LeagueContextRepository
from bot.database.repositories.player import PlayerRepository
from bot.database.session import (
    async_session_maker,
    engine,
    get_database_file_path,
    get_session,
    init_db,
    write_engine,
)
from bot.loader import bot, dp
from bot.middlewares.data_status import DataStatusMiddleware
from bot.middlewares.db import DatabaseSessionMiddleware
from bot.middlewares.live_view import LiveViewMiddleware
from bot.middlewares.throttling import ThrottlingMiddleware
from bot.services.background_sync import BackgroundSyncWorker
from bot.services.handler_services import HandlerServices
from bot.services.live_daemon import live_daemon
from bot.services.live_screen_updates import live_screen_updates
from bot.services.nba_api_adapter import NBAApiAdapter
from bot.services.official_analytics_service import OfficialAnalyticsService
from bot.services.player_search import PlayerSearchService


def configure_stats_provider(provider: NBAApiAdapter, search: PlayerSearchService) -> BackgroundSyncWorker:
    """Source adapter belongs to the worker; every screen receives a local provider."""
    from bot.services.application_services import build_application_services
    services = build_application_services(provider, live_daemon, get_session)
    worker, local = services.worker, services.local
    dp["services"] = HandlerServices(local, OfficialAnalyticsService(local), search)
    live_daemon.stats_provider = local
    live_daemon.sync_scheduler = services.scheduler
    return worker


async def on_startup(search_service: PlayerSearchService) -> None:
    """Execute startup procedures: initialize DB schema and pre-populate search cache."""
    logging.info("Initializing database schema...")
    logging.info("Application database: %s", get_database_file_path())
    await init_db()

    # Start the single-writer queue BEFORE any writes happen
    db_writer.start()
    logging.info("AsyncDatabaseWriter started.")
    database = get_database_file_path()
    if database is not None:
        from bot.database.archive_identity import fingerprint_links
        verified = await asyncio.to_thread(fingerprint_links, str(database.resolve()))
        logging.info("Archive identity candidates corroborated by unique season fingerprints: %s", len(verified))
    from bot.database.repositories.player_game_logs import PlayerGameLogRepository
    reused = await PlayerGameLogRepository.bootstrap_recent(get_session)
    logging.info("Recent player games restored from %s accepted final observations", reused)

    logging.info("Pre-warming league context cache...")
    async with get_session() as session:
        league_context_repo = LeagueContextRepository(session)
        prewarmed = await league_context_repo.prewarm_cache()
        logging.info(f"Successfully pre-warmed {prewarmed} league contexts into memory cache.")

    logging.info("Pre-loading players into PlayerSearchService memory cache...")
    async with get_session() as session:
        player_repo = PlayerRepository(session)
        count = await search_service.load_from_repository(player_repo)
    logging.info(f"Successfully loaded {count} players into search memory cache.")


async def main() -> None:
    """Apply the measured runtime policy for polling and restore it on every exit."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - [%(levelname)s] - %(name)s - %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)]
    )
    from bot.runtime_gc import runtime_gc_policy
    with runtime_gc_policy(config.gc_threshold0):
        await _run_bot()


async def _run_bot() -> None:
    """Run bot polling with registered middlewares and routers."""

    player_search_service = PlayerSearchService()
    logging.info("Starting NBA Stats Telegram Bot...")

    if "PLACEHOLDER" in config.bot_token or not config.bot_token:
        logging.warning("⚠️ BOT_TOKEN is not configured. Set your real token in .env")

    # Register Throttling Middleware (rate-limiting callback clicks)
    dp.callback_query.outer_middleware(ThrottlingMiddleware(max_clicks=3, window_seconds=1.0))
    dp.callback_query.outer_middleware(LiveViewMiddleware())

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
    from bot.filters import install_callback_prefix_gates
    install_callback_prefix_gates((compare_router, player_router, team_router,
                                  scoreboard_router, archive_router, glossary_router, common_router))
    dp.include_router(compare_router)
    dp.include_router(player_router)
    dp.include_router(team_router)
    dp.include_router(scoreboard_router)
    dp.include_router(archive_router)
    dp.include_router(glossary_router)
    dp.include_router(common_router)

    sync_worker = None
    monitor = None
    source_provider = None
    bot.session.middleware(DataStatusMiddleware())
    try:
        # Include startup in the cleanup boundary: a failed preload must not leak workers.
        from bot.database.native_reads import activate_native_reads
        activate_native_reads(engine)
        await on_startup(player_search_service)
        source_provider = NBAApiAdapter()
        sync_worker = configure_stats_provider(source_provider, player_search_service)
        sync_worker.start()
        live_daemon.start()
        from bot.handlers.scoreboard import render_live_view
        live_screen_updates.start(bot, partial(render_live_view, services=dp["services"]))
        from bot.services.operational_monitor import OperationalMonitor
        monitor = OperationalMonitor(sync_worker)
        monitor.start()

        for attempt in range(1, 6):
            try:
                await bot.delete_webhook(drop_pending_updates=False)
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
            if monitor is not None:
                await monitor.shutdown()
            await live_screen_updates.shutdown()
            await live_daemon.shutdown()
            if sync_worker is not None:
                await sync_worker.shutdown()
            if source_provider is not None:
                await source_provider.close()
            from bot.database.native_reads import shutdown_native_reads
            await shutdown_native_reads(engine)
            await db_writer.stop(timeout=30.0)
            logging.info("AsyncDatabaseWriter stopped.")
        finally:
            await asyncio.gather(bot.session.close(), engine.dispose(), write_engine.dispose())


if __name__ == "__main__":
    try:
        from bot.runtime_loop import run
        run(main(), backend=config.event_loop)
    except (KeyboardInterrupt, SystemExit):
        logging.info("Bot execution terminated.")
