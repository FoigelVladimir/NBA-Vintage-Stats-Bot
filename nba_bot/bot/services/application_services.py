"""Explicit assembly of source clients, durable workers and local read services."""
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from bot.services.background_sync import BackgroundSyncWorker
from bot.services.durable_live_scheduler import DurableLiveScheduler
from bot.services.live_daemon import LiveDaemon
from bot.services.live_policy import CDN_OPERATIONS, FALLBACK_OPERATIONS
from bot.services.local_stats_provider import LocalStatsProvider
from bot.services.nba_api_adapter import NBAApiAdapter
from bot.services.sync_sources import source_handlers


@dataclass(frozen=True)
class ApplicationServices:
    source: NBAApiAdapter
    local: LocalStatsProvider
    worker: BackgroundSyncWorker
    scheduler: DurableLiveScheduler


def build_application_services(source: NBAApiAdapter, daemon: LiveDaemon,
        session_factory: Callable[[], AbstractAsyncContextManager[AsyncSession]]) -> ApplicationServices:
    worker = BackgroundSyncWorker(source_handlers(source, session_factory=session_factory),
        session_factory=session_factory, concurrency=3,
        live_operations=frozenset({"get_game_box_score"}),
        fallback_operations=FALLBACK_OPERATIONS | {"get_scoreboard"})
    local = LocalStatsProvider(session_factory=session_factory, notify=worker.notify)
    return ApplicationServices(source, local, worker, DurableLiveScheduler(local, daemon))
