"""Adapt legacy test fixtures to explicit handler dependencies, outside production.

Old scenario tests configure module attributes. Their call adapter passes a frozen
service container explicitly; new architecture tests call the original functions.
"""

import functools
import importlib
import inspect

from bot.services.handler_services import HandlerServices
from bot.services.local_stats_provider import LocalStatsProvider
from bot.services.official_analytics_service import OfficialAnalyticsService
from bot.players.search import PlayerSearchService


def install() -> list[object]:
    modules = [
        importlib.import_module(name)
        for name in (
            "bot.handlers.common",
            "bot.players.handlers",
            "bot.teams.handlers",
            "bot.archive.handlers",
            "bot.live.handlers",
            "bot.comparison.handlers",
            "bot.glossary.handlers",
        )
    ]
    for module in modules:
        if getattr(module, "__legacy_dependency_harness__", False):
            continue
        module.__legacy_dependency_harness__ = True
        provider = LocalStatsProvider()
        module.stats_provider = provider
        module._stats_provider = provider
        module._analytics_service = OfficialAnalyticsService(provider)
        module._search_service = PlayerSearchService()
        module.player_search_service = module._search_service
        module._player_repo = None

        def set_provider(value, target=module):
            target.stats_provider = target._stats_provider = value
            target._analytics_service = OfficialAnalyticsService(value)

        for name in (
            "set_stats_provider",
            "set_team_stats_provider",
            "set_archive_stats_provider",
            "set_scoreboard_stats_provider",
        ):
            setattr(module, name, set_provider)
        for name, attribute in (
            ("set_analytics_service", "_analytics_service"),
            ("set_player_search_service", "_search_service"),
            ("set_player_repository", "_player_repo"),
        ):
            setattr(
                module,
                name,
                lambda value, attr=attribute, target=module: setattr(
                    target, attr, value
                ),
            )

        for name, function in list(vars(module).items()):
            if (
                not inspect.iscoroutinefunction(function)
                or function.__module__ != module.__name__
            ):
                continue
            parameters = inspect.signature(function).parameters
            if getattr(function, "__legacy_dependency_adapter__", False):
                continue
            if not {"services", "season_roster_repo"}.intersection(parameters):
                continue

            @functools.wraps(function)
            async def invoke(*args, __function=function, __module=module, **kwargs):
                parameters = inspect.signature(__function).parameters
                if "services" in parameters and "services" not in kwargs:
                    source = (
                        __module._stats_provider
                        if __module.__name__ == "bot.comparison.handlers"
                        else __module.stats_provider
                    )
                    search = (
                        __module.player_search_service
                        if __module.__name__.endswith("common")
                        else __module._search_service
                    )
                    kwargs["services"] = HandlerServices(
                        source, __module._analytics_service, search
                    )
                if (
                    "season_roster_repo" in parameters
                    and "season_roster_repo" not in kwargs
                ):
                    from bot.database.session import get_session
                    from bot.database.repositories.season_roster import (
                        SeasonRosterRepository,
                    )

                    async with get_session() as session:
                        kwargs["season_roster_repo"] = SeasonRosterRepository(session)
                        return await __function(*args, **kwargs)
                return await __function(*args, **kwargs)

            invoke.__legacy_dependency_adapter__ = True
            setattr(module, name, invoke)
    return modules
