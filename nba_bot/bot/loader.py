from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode

from bot.config import config

session = AiohttpSession(proxy=config.telegram_proxy) if config.telegram_proxy else None

bot = Bot(
    token=config.bot_token,
    session=session,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)
dp = Dispatcher()

from bot.services.official_analytics_service import OfficialAnalyticsService
from bot.services.stub_ai_analytics_service import StubAIAnalyticsService
from bot.database.repositories.league_context_repository import LeagueContextRepository

official_analytics_service = OfficialAnalyticsService()
ai_analytics_service = StubAIAnalyticsService(official_service=official_analytics_service)
