"""Local-only implementation of the screen contract. No network adapter is imported.

Missing/stale reads enqueue one durable job. Background transport is wired separately.
"""
from bot.security.admission import AdmissionDenied
from bot.security.validation import validated_request, job_arguments, integer
from collections.abc import Callable
import asyncio
from datetime import datetime, timezone
import json
from zoneinfo import ZoneInfo

from pydantic import TypeAdapter

from bot.database.models import Player
from bot.database.repositories.player import PlayerRepository
from bot.database.historical_reads import HistoricalReader
from bot.database.career_integrity import CAREER_FIELDS, clean_career_record
from bot.database.repositories.player import FORCED_RETIRED_PLAYER_IDS
from bot.database.repositories.season_roster import SeasonRosterRepository
from bot.database.repositories.sync import SyncRepository
from bot.schemas.archive import (AllDefensiveTeamDTO, AllNBATeamDTO, AllRookieTeamDTO,
    AllStarGameSummaryDTO, SeasonDraftDTO, SeasonPlayoffsSummaryDTO)
from bot.schemas.scoreboard import GameBoxScoreDTO, ScoreboardDTO
from bot.schemas.stats import (GameLogEntryDTO, PlayerAdvancedStatsDTO, PlayerBioDTO,
    PlayerCareerStatsDTO, PlayerSeasonStatsDTO, PlayerSeasonSummaryDTO)
from bot.schemas.team import LeagueStandingsDTO, TeamAdvancedStatsDTO, TeamRosterDTO
from bot.services.base_stats_provider import BaseStatsProvider, StatsServiceUnavailableError
from bot.services.screen_data_status import note_read

RESULT_TYPES = {
    "get_player_bio": PlayerBioDTO, "get_current_season_stats": PlayerSeasonStatsDTO,
    "get_career_stats": PlayerCareerStatsDTO, "get_seasons_list": list[PlayerSeasonSummaryDTO],
    "get_season_detail": PlayerSeasonStatsDTO, "get_game_log": list[GameLogEntryDTO],
    "get_advanced_stats": PlayerAdvancedStatsDTO, "get_team_roster": TeamRosterDTO,
    "get_standings": LeagueStandingsDTO, "get_playoffs_summary": SeasonPlayoffsSummaryDTO,
    "get_team_stats": TeamAdvancedStatsDTO, "get_league_team_ratings": list[TeamAdvancedStatsDTO],
    "get_historical_all_nba": list[AllNBATeamDTO], "get_all_star_game_summary": AllStarGameSummaryDTO,
    "get_all_rookie_team": AllRookieTeamDTO | None,
    "get_all_defensive_team": AllDefensiveTeamDTO | None, "get_draft_history": SeasonDraftDTO,
    "get_scoreboard": ScoreboardDTO, "get_game_box_score": GameBoxScoreDTO,
}


from bot.utils.season import current_season


def request_key(operation: str, arguments: dict) -> str:
    if operation not in RESULT_TYPES:
        raise ValueError("unsupported screen operation")
    # Current player datasets have no season argument, but cannot carry across a season boundary.
    period = current_season() if operation in (
        "get_current_season_stats", "get_advanced_stats") else ""
    key = operation + ":" + period + ":" + json.dumps(arguments, sort_keys=True, separators=(",", ":"))
    if len(key) > 300:
        raise ValueError("invalid data key")
    return key


class LocalStatsProvider(BaseStatsProvider):
    def __init__(self, *, session_factory=None, notify: Callable[[], None] | None = None):
        if session_factory is None:
            from bot.database.session import get_session
            session_factory = get_session
        self.session_factory = session_factory
        self.notify = notify

    async def _read(self, operation, arguments, *, force=False, snapshot_id=None):
        arguments = job_arguments(operation, arguments)
        snapshot_id = (integer(snapshot_id, minimum=0) or None) if snapshot_id is not None else None
        key = request_key(operation, arguments)
        async with self.session_factory() as session:
            repo = SyncRepository(session)
            snapshot = await repo.latest(key, snapshot_id=snapshot_id)
            if snapshot is None and snapshot_id:
                snapshot = await repo.latest(key)
            stale = snapshot is not None and snapshot.fresh_until is not None and (
                snapshot.fresh_until <= datetime.now(timezone.utc))
            legacy = None
            if snapshot is None:
                legacy = await self._legacy(session, operation, arguments)
                if legacy is not None and await self._static_local(session, operation, arguments):
                    return legacy
            if snapshot is None or stale or force:
                try:
                    await repo.enqueue(key, operation, arguments,
                        priority=100 if operation in ("get_scoreboard", "get_game_box_score") else 20,
                        retry_failed=force)
                except ValueError as exc:
                    note_read(refresh_denied=True)
                    if snapshot is None and legacy is None:
                        raise StatsServiceUnavailableError("Очередь обновления занята. Повторите чуть позже.") from exc
                else:
                    if self.notify:
                        self.notify()
            if snapshot is not None:
                note_read(snapshot, stale=stale)
                result = TypeAdapter(RESULT_TYPES[operation]).validate_python(snapshot.payload["value"])
                if hasattr(type(result), "model_fields"):
                    metadata = {"fetched_at": snapshot.fetched_at, "is_stale": stale,
                        "snapshot_id": snapshot.snapshot_id}
                    result = result.model_copy(update={k: v for k, v in metadata.items()
                        if k in type(result).model_fields})
                return result
            if legacy is not None:
                note_read(stale=True)
                return legacy
        note_read(unavailable=True)
        raise StatsServiceUnavailableError(
            "Данные ещё не сохранены. Обновление поставлено в очередь; повторите просмотр позже.")

    async def _legacy(self, session, operation, args):
        """Only explicit persistent datasets, never the transport's network fallback."""
        if operation in ("get_player_bio", "get_career_stats"):
            row = await PlayerRepository(session).get_by_id(args["player_id"])
            if row is None:
                return None
            if operation == "get_player_bio":
                return PlayerBioDTO(player_id=row.id, name=row.full_name,
                    position=row.position or "—", jersey_number=row.jersey or "—",
                    height=row.height or "—", weight=row.weight or "—",
                    draft=row.draft_info or "Нет данных", college_or_country=row.college or "—",
                    is_active=bool(row.is_active) and row.id not in FORCED_RETIRED_PLAYER_IDS,
                    team_name="Нет подтверждённой текущей команды" if row.is_active and row.id not in FORCED_RETIRED_PLAYER_IDS else "Завершил карьеру",
                    photo_url=f"https://cdn.nba.com/headshots/nba/latest/1040x760/{row.id}.png")
            return local_career_dto(clean_career_record({k: getattr(row, k) for k in CAREER_FIELDS}))
        if operation == "get_seasons_list":
            rows = await SeasonRosterRepository(session).get_player_season_appearances(args["player_id"])
            if not rows:
                return None
            periods = sorted({row.season for row in rows}, reverse=True)
            results = []
            for season in periods:
                splits = [row for row in rows if row.season == season]
                gp = sum(row.games_played for row in splits)
                points = sum(row.points for row in splits) if all(row.points is not None for row in splits) else None
                results.append(PlayerSeasonSummaryDTO(season_id=season,
                    team_abbreviation="/".join(sorted({row.team_tri for row in splits})),
                    gp=gp, pts_per_game=round(points / gp, 1) if points is not None and gp else None,
                    is_traded=len(splits) > 1,
                    traded_teams=sorted({row.team_tri for row in splits}) if len(splits) > 1 else []))
            return results
        if operation == "get_season_detail":
            rows = await SeasonRosterRepository(session).get_player_teams(args["player_id"], args["season_id"])
            if rows:
                gp = sum(r.games_played for r in rows)
                def total(field):
                    return sum(getattr(r, field) for r in rows) if all(getattr(r, field) is not None for r in rows) else None
                points, fgm, fga, ftm, fta = (total(k) for k in ("points", "fgm", "fga", "ftm", "fta"))
                teams = sorted({r.team_tri for r in rows})
                return PlayerSeasonStatsDTO(season=args["season_id"], gp=gp,
                    team_abbreviation="/".join(teams), is_traded=len(teams) > 1,
                    traded_teams=teams if len(teams) > 1 else [],
                    pts_per_game=round(points / gp, 1) if points is not None else None,
                    ast_per_game=None, fg_pct=round(fgm / fga, 3) if fgm is not None and fga else None,
                    ft_pct=round(ftm / fta, 3) if ftm is not None and fta else None,
                    fgm_per_game=fgm / gp if fgm is not None else None,
                    fga_per_game=fga / gp if fga is not None else None,
                    ftm_per_game=ftm / gp if ftm is not None else None,
                    fta_per_game=fta / gp if fta is not None else None,
                    available_fields=frozenset(k for k, v in (("pts_per_game", points),
                        ("fgm_per_game", fgm), ("fga_per_game", fga), ("ftm_per_game", ftm),
                        ("fta_per_game", fta)) if v is not None))
        if operation == "get_team_roster":
            saved = await SeasonRosterRepository(session).get_latest_snapshot(args["team_id"], args["season"])
            if saved:
                return TeamRosterDTO(team_id=saved.team_id, team_name=saved.team_name,
                    team_abbreviation=saved.team_tri, season=saved.season, players=saved.players,
                    fetched_at=saved.fetched_at, source="local_snapshot", is_stale=True)
        rules = {
            "get_historical_all_nba": ("all_nba_history", "get_historical_all_nba_roster"),
            "get_all_star_game_summary": ("all_star_history", "get_all_star_summary"),
            "get_all_rookie_team": ("all_rookie_history", "get_all_rookie_team"),
            "get_all_defensive_team": ("all_defensive_history", "get_all_defensive_team"),
        }
        if operation in rules:
            from importlib import import_module
            module, symbol = rules[operation]
            return await asyncio.to_thread(getattr(import_module("bot.analytics.rules." + module), symbol), args["season"])
        historical = HistoricalReader(session)
        if operation == "get_draft_history":
            return await historical.draft(args["season"])
        if operation == "get_standings" and args["season"] < current_season():
            return await historical.standings(args["season"])
        if operation == "get_playoffs_summary":
            from bot.database.seed_archive_data import HISTORICAL_SEASONS
            info = next((r for r in HISTORICAL_SEASONS if r["season_id"] == args["season"]), None)
            if info:
                return await historical.playoffs(args["season"], info["champion_name"],
                    info["runner_up_name"], info["finals_score"])
        if operation in ("get_team_stats", "get_league_team_ratings"):
            from bot.database.repositories.team_ratings_repository import TeamRatingsRepository
            ratings = await TeamRatingsRepository(session).get_by_season(args["season"])
            if not ratings and args["season"] < current_season():
                from bot.analytics.rules.team_ratings_history import calculate_historical_team_ratings
                ratings = await asyncio.to_thread(calculate_historical_team_ratings, args["season"])
            if operation == "get_team_stats":
                return next((r for r in ratings if r.team_id == args["team_id"]), None)
            return ratings or None
        return None

    async def _static_local(self, session, operation, args):
        if operation in ("get_player_bio", "get_career_stats", "get_seasons_list"):
            row = await PlayerRepository(session).get_by_id(args["player_id"])
            return row is not None and (not row.is_active or row.id in FORCED_RETIRED_PLAYER_IDS)
        period = args.get("season") or args.get("season_id")
        return bool(period and period < current_season())

    async def refresh(self, operation: str, arguments: dict, *, priority=50, retry_failed=False):
        """A UI refresh schedules work without waiting for a source or requiring a snapshot."""
        arguments = job_arguments(operation, arguments)
        try:
            async with self.session_factory() as session:
                await SyncRepository(session).enqueue(request_key(operation, arguments), operation,
                    arguments, priority=priority, retry_failed=retry_failed)
        except AdmissionDenied:
            note_read(refresh_denied=True)
            return False
        if self.notify:
            self.notify()
        return True

    @validated_request
    async def get_player_bio(self, player_id):
        return await self._read("get_player_bio", {"player_id": player_id})

    @validated_request
    async def get_current_season_stats(self, player_id):
        return await self._read("get_current_season_stats", {"player_id": player_id})

    @validated_request
    async def get_career_stats(self, player_id):
        return await self._read("get_career_stats", {"player_id": player_id})

    @validated_request
    async def get_seasons_list(self, player_id):
        return await self._read("get_seasons_list", {"player_id": player_id})

    @validated_request
    async def get_season_detail(self, player_id, season_id):
        return await self._read("get_season_detail", {"player_id": player_id, "season_id": season_id})

    @validated_request
    async def get_game_log(self, player_id, limit=5, season=None, season_type="Regular Season"):
        # All pages/users share the same input set; display limits never create extra jobs.
        if season is None:
            async with self.session_factory() as session:
                player = await session.get(Player, player_id)
                if player is not None and (not player.is_active or player_id in FORCED_RETIRED_PLAYER_IDS):
                    rows = await SeasonRosterRepository(session).get_player_season_appearances(player_id, season_type)
                    season = rows[0].season if rows else None
                else:
                    season = current_season()
        result = await self._read("get_game_log", {"player_id": player_id, "limit": 100,
            "season": season, "season_type": season_type})
        return result[:max(0, min(limit, 100))]

    @validated_request
    async def get_advanced_stats(self, player_id):
        return await self._read("get_advanced_stats", {"player_id": player_id})

    @validated_request
    async def get_team_roster(self, team_id, season=None):
        return await self._read("get_team_roster", {"team_id": team_id, "season": season or current_season()})

    @validated_request
    async def get_standings(self, season=None):
        return await self._read("get_standings", {"season": season or current_season()})

    @validated_request
    async def get_playoffs_summary(self, season):
        return await self._read("get_playoffs_summary", {"season": season})

    @validated_request
    async def get_team_stats(self, team_id, season=None):
        return await self._read("get_team_stats", {"team_id": team_id, "season": season or current_season()})

    @validated_request
    async def get_league_team_ratings(self, season=None, force_refresh=False):
        return await self._read("get_league_team_ratings", {"season": season or current_season(),
            "force_refresh": False}, force=force_refresh)

    @validated_request
    async def get_historical_all_nba(self, season):
        return await self._read("get_historical_all_nba", {"season": season})

    @validated_request
    async def get_all_star_game_summary(self, season):
        return await self._read("get_all_star_game_summary", {"season": season})

    @validated_request
    async def get_all_rookie_team(self, season):
        return await self._read("get_all_rookie_team", {"season": season})

    @validated_request
    async def get_all_defensive_team(self, season):
        return await self._read("get_all_defensive_team", {"season": season})

    @validated_request
    async def get_draft_history(self, season):
        return await self._read("get_draft_history", {"season": season})

    @validated_request
    async def get_scoreboard(self, game_date=None):
        day = game_date or datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
        return await self._read("get_scoreboard", {"game_date": day})

    @validated_request
    async def get_game_box_score(self, game_id, *, snapshot_id=None):
        if not isinstance(game_id, str) or len(game_id) != 10 or not game_id.isdigit():
            raise StatsServiceUnavailableError("Некорректный идентификатор матча.")
        return await self._read("get_game_box_score", {"game_id": game_id}, snapshot_id=snapshot_id)

    @validated_request
    async def invalidate_scoreboard_cache(self, date_str=None):
        day = date_str or datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
        try:
            await self._read("get_scoreboard", {"game_date": day}, force=True)
        except StatsServiceUnavailableError:
            pass  # enqueue happened; invalidation never waits for a remote answer


def local_career_dto(record: dict) -> PlayerCareerStatsDTO | None:
    """Read persisted totals without fabricating missing metrics or historical 3P."""
    gp = record.get("gp_career")
    if not gp or any(record.get(k) is None for k in ("pts_career", "reb_career", "ast_career")):
        return None
    values = dict(gp_total=gp, pts_total=record["pts_career"], reb_total=record["reb_career"],
        ast_total=record["ast_career"], fg_pct=record.get("fg_pct"),
        fg3_pct=record.get("fg3_pct"), ft_pct=record.get("ft_pct"))
    payload = record.get("career_payload")
    if isinstance(payload, dict):
        sets = payload.get("resultSets", [])
        if isinstance(sets, dict):
            sets = [sets]
        totals = next((rs for rs in sets if rs.get("name") == "CareerTotalsRegularSeason"), None)
        if totals and totals.get("rowSet"):
            raw = dict(zip(totals["headers"], totals["rowSet"][0]))
            # Require consistency with trusted scalar totals, never mix different periods.
            if raw.get("GP") == gp and all(raw.get(k) == values[v] for k, v in
                    (("PTS", "pts_total"), ("REB", "reb_total"), ("AST", "ast_total"))):
                meaningful = bool(raw.get("FGA")) or bool(raw.get("MIN"))
                if meaningful:
                    for raw_key, key in (("MIN", "min_total"), ("STL", "stl_total"), ("BLK", "blk_total")):
                        value = raw.get(raw_key)
                        values[key] = value if value is not None and (value != 0 or raw_key != "MIN") else None
                    for attempts, made, key in (("FGA", "FGM", "fg_pct"),
                            ("FTA", "FTM", "ft_pct"), ("FG3A", "FG3M", "fg3_pct")):
                        if raw.get(attempts) and raw.get(made) is not None:
                            values[key] = round(raw[made] / raw[attempts], 3)
                        elif raw.get(attempts) == 0:
                            values[key] = None
    for total, average in (("pts_total", "pts_per_game"), ("reb_total", "reb_per_game"),
            ("ast_total", "ast_per_game"), ("min_total", "min_per_game"),
            ("stl_total", "stl_per_game"), ("blk_total", "blk_per_game")):
        if values.get(total) is not None:
            values[average] = round(values[total] / gp, 1)
    return PlayerCareerStatsDTO(**values)
