"""Explicit persistent-read strategies; no HTTP or implicit registration."""

import asyncio
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from bot.analytics.rules.all_star_history import get_all_star_summary
from bot.analytics.rules.draft_history import get_historical_draft
from bot.database.career_integrity import CAREER_FIELDS, clean_career_record
from bot.database.models import Player
from bot.database.primary_history import all_defensive as get_all_defensive_team
from bot.database.primary_history import all_nba as get_historical_all_nba_roster
from bot.database.primary_history import all_rookie as get_all_rookie_team
from bot.database.repositories.player import FORCED_RETIRED_PLAYER_IDS
from bot.database.repositories.season_roster import SeasonRosterRepository
from bot.database.repositories.sync import SyncRepository
from bot.domain.operation_registry import build_operation_registry
from bot.schemas.operations import current_season, request_key
from bot.schemas.stats import (
    GameLogEntryDTO,
    PlayerBioDTO,
    PlayerSeasonStatsDTO,
    PlayerSeasonSummaryDTO,
)
from bot.schemas.team import LeagueStandingsDTO, TeamMetadataDTO, TeamRosterDTO


async def read_team_metadata(
    session: AsyncSession, operation: str, args: dict[str, Any]
) -> object:
    from bot.database.models import Team

    team = await session.get(Team, args["team_id"])
    if team and team.conference in ("East", "West") and team.division:
        try:
            return TeamMetadataDTO.model_validate(
                dict(
                    team_id=team.id, conference=team.conference, division=team.division
                )
            )
        except ValueError:
            return None

    return None


async def read_current_season_stats(
    session: AsyncSession, operation: str, args: dict[str, Any]
) -> object:
    from bot.database.models import LivePlayerSeason

    row = await session.get(
        LivePlayerSeason, (args["player_id"], current_season(), "Regular Season")
    )
    if row is not None and row.totals["gp"]:
        gp = row.totals["gp"]
        values = {
            field + "_per_game": row.totals[field] / gp
            if row.totals[field] is not None
            else None
            for field in (
                "pts",
                "reb",
                "ast",
                "fgm",
                "fga",
                "fg3m",
                "fg3a",
                "ftm",
                "fta",
            )
        }
        return PlayerSeasonStatsDTO.model_validate(
            dict(
                season=row.season,
                gp=gp,
                observed_games_only=True,
                min_per_game=row.totals["seconds"] / (60 * gp),
                **values,
            )
        )

    return None


async def read_career_stats(
    session: AsyncSession, operation: str, args: dict[str, Any]
) -> object:
    from bot.database.archive_read_repository import get_player_career_stats

    archived = await asyncio.to_thread(get_player_career_stats, args["player_id"])
    if archived is not None:
        return archived

    return None


async def read_player_bio(
    session: AsyncSession, operation: str, args: dict[str, Any]
) -> object:
    row = await session.get(Player, args["player_id"])
    if row is None:
        if operation == "get_player_bio" and args["player_id"] < 0:
            from bot.database.archive_read_repository import get_source_player_bio

            return await asyncio.to_thread(get_source_player_bio, args["player_id"])
        return None
    if operation == "get_player_bio":
        return PlayerBioDTO(
            player_id=row.id,
            name=row.full_name,
            position=row.position or "—",
            jersey_number=row.jersey or "—",
            height=row.height or "—",
            weight=row.weight or "—",
            draft=row.draft_info or "Нет данных",
            college_or_country=row.college or "—",
            is_active=row.is_active
            if row.id not in FORCED_RETIRED_PLAYER_IDS
            else False,
            team_name="Нет подтверждённой текущей команды"
            if row.is_active and row.id not in FORCED_RETIRED_PLAYER_IDS
            else "Статус и текущая команда неизвестны"
            if row.is_active is None
            else "Завершил карьеру",
            photo_url=f"https://cdn.nba.com/headshots/nba/latest/1040x760/{row.id}.png"
            if row.id > 0
            else "",
        )
    from bot.database.career_dto import local_career_dto

    return local_career_dto(
        clean_career_record({k: getattr(row, k) for k in CAREER_FIELDS})
    )

    return None


async def read_seasons_list(
    session: AsyncSession, operation: str, args: dict[str, Any]
) -> object:
    from bot.database.archive_read_repository import get_player_season_summaries

    archived = await asyncio.to_thread(get_player_season_summaries, args["player_id"])
    rows = await SeasonRosterRepository(session).get_player_season_appearances(
        args["player_id"]
    )
    if archived and rows:
        # The approved archive is authoritative for covered seasons; the single DB's
        # API cache may add a newer season that has not reached the static archive.
        by_season = {item.season_id: item for item in archived}
        for row in rows:
            if row.season not in by_season:
                by_season[row.season] = PlayerSeasonSummaryDTO(
                    season_id=row.season,
                    team_abbreviation=row.team_tri,
                    gp=row.games_played,
                    pts_per_game=(
                        row.points / row.games_played
                        if row.points is not None and row.games_played
                        else None
                    ),
                )
        return sorted(by_season.values(), key=lambda item: item.season_id, reverse=True)
    if archived:
        return archived
    if not rows:
        return []
    periods = sorted({row.season for row in rows}, reverse=True)
    results = []
    for season in periods:
        splits = [row for row in rows if row.season == season]
        gp = sum(row.games_played for row in splits)
        points = (
            sum(row.points for row in splits if row.points is not None)
            if all(row.points is not None for row in splits)
            else None
        )
        results.append(
            PlayerSeasonSummaryDTO(
                season_id=season,
                team_abbreviation="/".join(sorted({row.team_tri for row in splits})),
                gp=gp,
                pts_per_game=round(points / gp, 1)
                if points is not None and gp
                else None,
                is_traded=len(splits) > 1,
                traded_teams=sorted({row.team_tri for row in splits})
                if len(splits) > 1
                else [],
            )
        )
    return results

    return None


async def read_season_detail(
    session: AsyncSession, operation: str, args: dict[str, Any]
) -> object:
    from bot.database.archive_read_repository import get_player_season_detail

    archived = await asyncio.to_thread(
        get_player_season_detail, args["player_id"], args["season_id"]
    )
    if archived is not None:
        return archived
    rows = await SeasonRosterRepository(session).get_player_teams(
        args["player_id"], args["season_id"]
    )
    if rows:
        gp = sum(r.games_played for r in rows)

        def total(field: str) -> float | None:
            return (
                sum(getattr(r, field) for r in rows)
                if all(getattr(r, field) is not None for r in rows)
                else None
            )

        points, fgm, fga, ftm, fta = (
            total(k) for k in ("points", "fgm", "fga", "ftm", "fta")
        )
        teams = sorted({r.team_tri for r in rows})
        return PlayerSeasonStatsDTO(
            season=args["season_id"],
            gp=gp,
            team_abbreviation="/".join(teams),
            is_traded=len(teams) > 1,
            traded_teams=teams if len(teams) > 1 else [],
            pts_per_game=round(points / gp, 1) if points is not None else None,
            ast_per_game=None,
            fg_pct=round(fgm / fga, 3) if fgm is not None and fga else None,
            ft_pct=round(ftm / fta, 3) if ftm is not None and fta else None,
            fgm_per_game=fgm / gp if fgm is not None else None,
            fga_per_game=fga / gp if fga is not None else None,
            ftm_per_game=ftm / gp if ftm is not None else None,
            fta_per_game=fta / gp if fta is not None else None,
            available_fields=frozenset(
                k
                for k, v in (
                    ("pts_per_game", points),
                    ("fgm_per_game", fgm),
                    ("fga_per_game", fga),
                    ("ftm_per_game", ftm),
                    ("fta_per_game", fta),
                )
                if v is not None
            ),
        )

    return None


async def read_game_log(
    session: AsyncSession, operation: str, args: dict[str, Any]
) -> object:
    from bot.database.primary_history import game_log

    archived = await asyncio.to_thread(
        game_log,
        args["player_id"],
        args.get("season"),
        args.get("season_type", "Regular Season"),
    )
    if archived:
        return archived
    saved = await SyncRepository(session).latest(request_key(operation, args))
    return (
        [GameLogEntryDTO.model_validate(row) for row in saved.payload["value"]]
        if saved
        else []
    )

    return None


async def read_team_roster(
    session: AsyncSession, operation: str, args: dict[str, Any]
) -> object:
    saved = await SeasonRosterRepository(session).get_latest_snapshot(
        args["team_id"], args["season"]
    )
    if saved:
        return TeamRosterDTO(
            team_id=saved.team_id,
            team_name=saved.team_name,
            team_abbreviation=saved.team_tri,
            season=saved.season,
            players=saved.players,
            fetched_at=saved.fetched_at,
            source="local_snapshot",
            is_stale=False,
        )

    return None


async def read_standings(
    session: AsyncSession, operation: str, args: dict[str, Any]
) -> object:
    if args["season"] >= current_season():
        return None
    from bot.analytics.rules.standings_history import get_historical_standings

    return await asyncio.to_thread(get_historical_standings, args["season"])

    return None


async def read_standings_current(
    session: AsyncSession, operation: str, args: dict[str, Any]
) -> object:
    from bot.database.primary_history import rows
    from bot.schemas.team import TeamStandingEntryDTO

    members = await asyncio.to_thread(
        rows,
        "SELECT * FROM archive_current_team_membership WHERE season=?",
        (args["season"],),
    )
    if members:
        entries = [
            TeamStandingEntryDTO(
                team_id=r["team_id"],
                team_name=r["team_name"],
                abbreviation=r["abbreviation"],
                conference=r["conference"],
                games_back="—",
                streak="—",
                l10="—",
            )
            for r in members
        ]
        return LeagueStandingsDTO(
            season=args["season"],
            results_available=False,
            east=[r for r in entries if r.conference == "East"],
            west=[r for r in entries if r.conference == "West"],
        )

    return None


async def read_playoffs_summary(
    session: AsyncSession, operation: str, args: dict[str, Any]
) -> object:
    from bot.analytics.rules.playoffs_history import build_playoffs_summary

    return await asyncio.to_thread(build_playoffs_summary, args["season"])

    return None


async def read_team_stats(
    session: AsyncSession, operation: str, args: dict[str, Any]
) -> object:
    from bot.database.repositories.team_ratings_repository import TeamRatingsRepository

    ratings = await TeamRatingsRepository(session).get_by_season(args["season"])
    if not ratings and args["season"] < current_season():
        from bot.analytics.rules.team_ratings_history import (
            calculate_historical_team_ratings,
        )

        ratings = await asyncio.to_thread(
            calculate_historical_team_ratings, args["season"]
        )
    if operation == "get_team_stats":
        return next((r for r in ratings if r.team_id == args["team_id"]), None)
    return ratings or None

    return None


HISTORY_READERS = {
    "get_historical_all_nba": get_historical_all_nba_roster,
    "get_all_star_game_summary": get_all_star_summary,
    "get_all_rookie_team": get_all_rookie_team,
    "get_all_defensive_team": get_all_defensive_team,
    "get_draft_history": get_historical_draft,
}


async def read_history(
    session: AsyncSession, operation: str, args: dict[str, Any]
) -> object:
    return await asyncio.to_thread(HISTORY_READERS[operation], args["season"])


READERS = {
    "get_team_metadata": (read_team_metadata,),
    "get_current_season_stats": (read_current_season_stats,),
    "get_career_stats": (
        read_career_stats,
        read_player_bio,
    ),
    "get_player_bio": (read_player_bio,),
    "get_seasons_list": (read_seasons_list,),
    "get_season_detail": (read_season_detail,),
    "get_game_log": (read_game_log,),
    "get_team_roster": (read_team_roster,),
    "get_standings": (
        read_standings,
        read_standings_current,
    ),
    "get_playoffs_summary": (read_playoffs_summary,),
    "get_team_stats": (read_team_stats,),
    "get_league_team_ratings": (read_team_stats,),
    "get_historical_all_nba": (read_history,),
    "get_all_star_game_summary": (read_history,),
    "get_all_rookie_team": (read_history,),
    "get_all_defensive_team": (read_history,),
    "get_draft_history": (read_history,),
}

LEGACY_OPERATIONS = frozenset(
    {
        "get_team_metadata",
        "get_current_season_stats",
        "get_career_stats",
        "get_player_bio",
        "get_seasons_list",
        "get_season_detail",
        "get_game_log",
        "get_team_roster",
        "get_standings",
        "get_playoffs_summary",
        "get_team_stats",
        "get_league_team_ratings",
        "get_historical_all_nba",
        "get_all_star_game_summary",
        "get_all_rookie_team",
        "get_all_defensive_team",
        "get_draft_history",
    }
)
READERS = build_operation_registry(READERS.items(), required=LEGACY_OPERATIONS)


async def read_legacy(
    session: AsyncSession, operation: str, arguments: dict[str, Any]
) -> object:
    """Try only declared strategies in stable order for the requested operation."""
    for reader in READERS.get(operation, ()):
        value = await reader(session, operation, arguments)
        if value is not None:
            return value
    return None
