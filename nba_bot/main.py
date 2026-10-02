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
from bot.database.repositories.player import PlayerRepository
from bot.database.session import async_session_maker, get_session, init_db
from bot.handlers.common import player_search_service, router as common_router
from bot.loader import bot, dp
from bot.middlewares.db import DatabaseSessionMiddleware


from bot.database.repositories.archive import ArchiveRepository
from bot.database.repositories.league_context_repository import LeagueContextRepository
from bot.database.seed_archive_data import HISTORICAL_SEASONS


async def on_startup() -> None:
    """Execute startup procedures: initialize DB schema and pre-populate search cache."""
    logging.info("Initializing database schema...")
    await init_db()

    logging.info("Checking and seeding historical NBA seasons archive...")
    async with get_session() as session:
        archive_repo = ArchiveRepository(session)
        arch_count = await archive_repo.count()
        if arch_count < len(HISTORICAL_SEASONS):
            saved = await archive_repo.bulk_upsert(HISTORICAL_SEASONS)
            logging.info(f"Successfully seeded {saved} historical NBA seasons into database.")
        else:
            logging.info(f"Historical seasons archive verified: {arch_count} records present.")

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

    # Execute startup hook
    await on_startup()

    # Drop pending updates and start polling
    try:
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
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logging.info("Bot execution terminated.")
