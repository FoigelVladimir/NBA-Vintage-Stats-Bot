import asyncio
import logging
import time
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Final, Optional, Union

from nba_api.stats.endpoints import (
    commonplayerinfo,
    commonteamroster,
    leaguestandingsv3,
    playercareerstats,
    playergamelog,
    teamestimatedmetrics,
)

from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry
from bot.config import config
from bot.database.adapter_history_reads import (
    get_local_player_draft_info,
    get_local_player_row,
)
from bot.live.source import LiveNBASource, parse_game_start_time as parse_game_start_time
from bot.schemas.archive import (
    AllNBATeamDTO,
    AllStarGameSummaryDTO,
    SeasonDraftDTO,
    SeasonPlayoffsSummaryDTO,
)
from bot.schemas.stats import (
    GameLogEntryDTO,
    PlayerAdvancedStatsDTO,
    PlayerBioDTO,
    PlayerCareerStatsDTO,
    PlayerSeasonStatsDTO,
    PlayerSeasonSummaryDTO,
)
from bot.schemas.team import (
    LeagueStandingsDTO,
    RosterPlayerDTO,
    TeamAdvancedStatsDTO,
    TeamRosterDTO,
    TeamStandingEntryDTO,
)
from bot.services.base_stats_provider import (
    BaseStatsProvider,
    StatsServiceUnavailableError,
)
from bot.services.cache_service import CacheService
from bot.services.nba_response_parsers import TEAM_ID_TO_ABBR as TEAM_ID_TO_ABBR
from bot.services.nba_response_parsers import (
    build_season_stats_dto,
    resolve_career_totals,
)
from bot.services.nba_response_parsers import (
    format_iso_minutes as format_iso_minutes,
)
from bot.services.nba_response_parsers import (
    safe_extract_result_set as safe_extract_result_set,
)

from bot.services.nba_stats_transport import NBA_HEADERS as NBA_HEADERS

logger = logging.getLogger(__name__)




# Cache TTL constants
TTL_DYNAMIC: Final[int] = 43200  # 12 hours for active season and game logs
TTL_STANDINGS: Final[int] = 7200  # 2 hours for league standings
TTL_STATIC: Final[Optional[int]] = None  # Permanent in-memory for completed history


class CircuitState(str, Enum):
    """States for external network Circuit Breaker state machine."""
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class CircuitBreaker:
    """Circuit Breaker pattern implementation protecting worker pool from cascading failures."""

    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: float = 120.0,
    ) -> None:
        """Initialize circuit breaker with failure threshold and recovery timeout in seconds."""
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.last_failure_time: float = 0.0

    def can_execute(self) -> bool:
        """Check whether request execution is permitted by circuit breaker state."""
        now = time.time()
        if self.state == CircuitState.OPEN:
            if now - self.last_failure_time >= self.recovery_timeout:
                self.state = CircuitState.HALF_OPEN
                return True
            return False
        return True

    def record_success(self) -> None:
        """Record successful invocation, resetting failures and closing circuit."""
        self.failure_count = 0
        self.state = CircuitState.CLOSED

    def record_failure(self) -> None:
        """Record failed invocation. Opens circuit when failure threshold reached."""
        self.failure_count += 1
        self.last_failure_time = time.time()
        if self.state == CircuitState.HALF_OPEN or self.failure_count >= self.failure_threshold:
            self.state = CircuitState.OPEN

    def reset(self) -> None:
        """Reset circuit breaker back to initial CLOSED state."""
        self.failure_count = 0
        self.state = CircuitState.CLOSED
        self.last_failure_time = 0.0


TEAM_EMOJIS: Final[dict[str, str]] = {
    "ATL": "🦅", "BOS": "☘️", "BKN": "⚪️", "CHA": "🐝", "CHI": "🐂",
    "CLE": "⚔️", "DAL": "🐴", "DEN": "⛏", "DET": "🔧", "GSW": "🌉",
    "HOU": "🚀", "IND": "🏎", "LAC": "⛵️", "LAL": "👑", "MEM": "🐻",
    "MIA": "🔥", "MIL": "🦌", "MIN": "🐺", "NOP": "⚜️", "NYK": "🟠",
    "OKC": "⚡️", "ORL": "🪄", "PHI": "🔵", "PHX": "☀️", "POR": "🌲",
    "SAC": "👑", "SAS": "🤠", "TOR": "🦖", "UTA": "🎷", "WAS": "🧙",
}


def convert_height(raw_height: Optional[str]) -> str:
    """Convert NBA height string '6-8' into '2.03 м (6\\'8")'."""
    if not raw_height or "-" not in str(raw_height):
        return str(raw_height or "N/A")
    try:
        feet, inches = map(int, str(raw_height).split("-"))
        total_cm = (feet * 30.48) + (inches * 2.54)
        meters = total_cm / 100.0
        return f"{meters:.2f} м ({feet}'{inches}\")"
    except Exception:
        return str(raw_height)


def convert_weight(raw_weight: Optional[str]) -> str:
    """Convert NBA weight string '225' into '102 кг (225 lbs)'."""
    if not raw_weight or not str(raw_weight).isdigit():
        return str(raw_weight or "N/A")
    try:
        lbs = int(raw_weight)
        kg = int(round(lbs * 0.453592))
        return f"{kg} кг ({lbs} lbs)"
    except Exception:
        return f"{raw_weight} lbs"


def format_draft(year: Any, round_num: Any, pick_num: Any) -> str:
    """Format draft details into readable string."""
    if not year or str(year).lower() in ("undrafted", "none", "0"):
        return "Не выбран на драфте"
    try:
        return f"{year} г., Раунд {round_num}, Пик {pick_num}"
    except Exception:
        return f"{year} г."




def _current_season_label() -> str:
    # Lazy import avoids the provider/adapter startup cycle.
    from bot.schemas.operations import current_season
    return current_season()


class NBAApiAdapter(LiveNBASource, BaseStatsProvider):
    """Resilient statistics provider adapter integrating nba_api with rate-limiting and caching."""

    def __init__(self, cache_service: Optional[CacheService] = None, proxy: Optional[str] = None,
                 *, live_source_mode: str | None = None, prefer_local_history: bool = True) -> None:
        """Initialize adapter with optional caching service, proxy, circuit breaker and rate limiter."""
        self.cache = cache_service or CacheService()
        self.live_source_mode = live_source_mode or config.live_source_mode
        if self.live_source_mode not in ("stats_only", "cdn_primary"):
            raise ValueError("invalid live source mode")
        from bot.services.request_budget import PriorityRequestGate
        self._stats_gate = PriorityRequestGate()
        self._web_gate = PriorityRequestGate()
        self.prefer_local_history = prefer_local_history
        from bot.services.nba_stats_transport import install_checked_stats_session
        install_checked_stats_session()
        self._proxy = proxy or getattr(config, "nba_proxy", None)
        self._proxies = list(dict.fromkeys([p for p in [self._proxy, *config.nba_proxies] if p]))
        self._proxy_index = 0
        if self._proxies:
            self._proxy = self._proxies[0]
        self._semaphore = asyncio.Semaphore(1)
        self._last_request_time: float = 0.0
        self._min_request_interval: float = 2.0  # bounded NBA Stats request budget
        self._cdn_semaphore = asyncio.Semaphore(1)
        self._cdn_blocked_until = 0.0
        self._cdn_blocked_status = 429
        self._cdn_last_request = 0.0
        self.circuit_breaker = CircuitBreaker()
        self.last_ratings_sync_time: Optional[str] = None
        self._ratings_sync_checked_value: object = None
        self.is_ratings_fallback: bool = False
        self.persist_legacy = True
        self._blocked_until = 0.0
        self._blocked_status = 429

    async def close(self) -> None:
        client = getattr(self, "_web_box_client", None)
        if client is not None:
            await client.close()
        await self.cache.close()

    async def _execute_with_resilience(self, sync_func, *args, **kwargs):
        from bot.services.nba_stats_transport import execute_stats_request
        return await execute_stats_request(self, sync_func, *args, **kwargs)

    @staticmethod
    def _resolve_career_totals(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return resolve_career_totals(rows)

    @staticmethod
    def _build_season_stats_dto(row: dict[str, Any]) -> PlayerSeasonStatsDTO:
        return build_season_stats_dto(row)

    @staticmethod
    def _is_player_retired_static(player_id: int) -> bool:
        """Check retirement from the configured database."""
        row = NBAApiAdapter._get_local_player_row(player_id)
        return bool(row is not None and not row.get("is_active"))

    @staticmethod
    def _get_local_player_row(player_id: int) -> Optional[dict[str, Any]]:
        return get_local_player_row(player_id)

    @staticmethod
    def _get_local_player_draft_info(player_id: int) -> Optional[str]:
        return get_local_player_draft_info(player_id)

    @staticmethod
    def _get_static_player_name(player_id: int) -> Optional[str]:
        """Read the stored player identity."""
        row = NBAApiAdapter._get_local_player_row(player_id)
        return row.get("full_name") if row else None

    @staticmethod
    def _write_session():
        """Provide the configured write context, independently injectable in tests."""
        from bot.database.session import get_session
        return get_session()

    @staticmethod
    async def _upsert_player_career_to_local_db(player_id: int, data: dict[str, Any]) -> None:
        """Persist fetched career totals into SQLite for zero-network future lookups."""
        try:
            rs = safe_extract_result_set(data, target_name="CareerTotalsRegularSeason")
            if not rs or not rs.get("rowSet"):
                return
            headers = rs.get("headers", [])
            row = dict(zip(headers, rs["rowSet"][0]))
            gp = int(row.get("GP") or 0)
            pts = float(row.get("PTS") or 0.0)
            reb = float(row.get("REB") or 0.0)
            ast = float(row.get("AST") or 0.0)

            raw_fg = row.get("FG_PCT") if row.get("FG_PCT") is not None else row.get("fg_pct")
            raw_fg3 = row.get("FG3_PCT") if row.get("FG3_PCT") is not None else row.get("fg3_pct")
            raw_ft = row.get("FT_PCT") if row.get("FT_PCT") is not None else row.get("ft_pct")

            if raw_fg is None:
                fga = row.get("FGA") if row.get("FGA") is not None else row.get("fga")
                fgm = row.get("FGM") if row.get("FGM") is not None else row.get("fgm")
                if fga and float(fga) > 0 and fgm is not None:
                    raw_fg = round(float(fgm) / float(fga), 4)

            if raw_fg3 is None:
                fg3a = row.get("FG3A") if row.get("FG3A") is not None else row.get("fg3a")
                fg3m = row.get("FG3M") if row.get("FG3M") is not None else row.get("fg3m")
                if fg3a and float(fg3a) > 0 and fg3m is not None:
                    raw_fg3 = round(float(fg3m) / float(fg3a), 4)

            if raw_ft is None:
                fta = row.get("FTA") if row.get("FTA") is not None else row.get("fta")
                ftm = row.get("FTM") if row.get("FTM") is not None else row.get("ftm")
                if fta and float(fta) > 0 and ftm is not None:
                    raw_ft = round(float(ftm) / float(fta), 4)

            if row.get("FGA") == 0 and raw_fg in (None, 0, 0.0):
                raw_fg = None
            if row.get("FG3A") == 0 and raw_fg3 in (None, 0, 0.0):
                raw_fg3 = None
            if row.get("FTA") == 0 and raw_ft in (None, 0, 0.0):
                raw_ft = None
            fg_pct = float(raw_fg) if raw_fg is not None else None
            fg3_pct = float(raw_fg3) if raw_fg3 is not None else None
            ft_pct = float(raw_ft) if raw_ft is not None else None
            from sqlalchemy import update

            from bot.database.models import Player
            from bot.database.write_operations import write_statements
            async with NBAApiAdapter._write_session() as session:
                await write_statements(session, [
                    update(Player).where(Player.id == player_id).values(
                        gp_career=gp, pts_career=pts, reb_career=reb, ast_career=ast,
                        fg_pct=fg_pct, fg3_pct=fg3_pct, ft_pct=ft_pct, career_payload=data,
                    )
                ])
        except Exception as exc:
            logger.debug(f"Failed to upsert career stats for player {player_id}: {exc}")
            raise

    @staticmethod
    async def _upsert_player_bio_to_local_db(
        player_id: int,
        height: Optional[str],
        weight: Optional[str],
        position: Optional[str],
        jersey: Optional[str],
        college: Optional[str] = None
    ) -> None:
        """Persist fetched bio attributes into SQLite."""
        try:
            from sqlalchemy import func, update

            from bot.database.models import Player
            from bot.database.write_operations import write_statements
            values = {
                name: func.coalesce(value, getattr(Player, name))
                for name, value in dict(height=height, weight=weight, position=position,
                                        jersey=jersey, college=college).items()
            }
            async with NBAApiAdapter._write_session() as session:
                await write_statements(session, [
                    update(Player).where(Player.id == player_id).values(**values)
                ])
        except Exception as exc:
            logger.debug(f"Failed to upsert bio for player {player_id}: {exc}")

    async def get_player_bio(self, player_id: int) -> PlayerBioDTO:
        """Fetch biographical data for player from cache, local SQLite WAL, or CommonPlayerInfo endpoint."""
        cache_key = self.cache.build_key(player_id, "bio")
        cached = await self.cache.get(cache_key)
        if cached:
            dto = PlayerBioDTO.model_validate(cached)
            from bot.database.repositories.player import FORCED_RETIRED_PLAYER_IDS
            if player_id in FORCED_RETIRED_PLAYER_IDS and dto.is_active:
                dto = dto.model_copy(update={"is_active": False})
            return dto

        # Zero-Network I/O check for retired/historical players

        local_p = self._get_local_player_row(player_id)
        from bot.database.repositories.player import FORCED_RETIRED_PLAYER_IDS
        is_retired = False
        if player_id in FORCED_RETIRED_PLAYER_IDS:
            is_retired = True
        elif local_p is not None and not bool(local_p.get("is_active", True)):
            is_retired = True
        elif self._is_player_retired_static(player_id):
            is_retired = True

        if is_retired and self.prefer_local_history:
            h = local_p.get("height") if local_p else None
            w = local_p.get("weight") if local_p else None
            pos = local_p.get("position") if local_p else None
            jersey = local_p.get("jersey") if local_p else None
            draft_info = (local_p.get("draft_info") if local_p else None) or self._get_local_player_draft_info(player_id) or "Нет данных"
            college = (local_p.get("college") if local_p else None) or "N/A"
            name = (local_p.get("full_name") if local_p else None) or self._get_static_player_name(player_id) or "Unknown"

            bio_dto = PlayerBioDTO(
                player_id=player_id,
                name=name,
                position=pos or "N/A",
                jersey_number=jersey or "N/A",
                team_name="Завершил карьеру",
                height=convert_height(h) if h else "N/A",
                weight=convert_weight(w) if w else "N/A",
                draft=draft_info,
                college_or_country=college,
                is_active=False,
                photo_url=f"https://cdn.nba.com/headshots/nba/latest/1040x760/{player_id}.png",
            )
            await self.cache.set(cache_key, bio_dto.model_dump(), ttl=TTL_STATIC)
            return bio_dto


        def _fetch():
            endpoint = commonplayerinfo.CommonPlayerInfo(
                player_id=player_id,
                headers=NBA_HEADERS,
                timeout=10,
                proxy=self._proxy,
            )
            return endpoint.get_dict()

        data = await self._execute_with_resilience(_fetch)
        try:
            rs = safe_extract_result_set(data, target_name="CommonPlayerInfo")
            row_dict = dict(zip(rs["headers"], rs["rowSet"][0]))
        except (IndexError, KeyError, TypeError) as e:
            raise StatsServiceUnavailableError("Не удалось разобрать данные биографии игрока.") from e

        is_active = str(row_dict.get("ROSTERSTATUS", "")).lower() == "active"
        from bot.database.repositories.player import FORCED_RETIRED_PLAYER_IDS
        if player_id in FORCED_RETIRED_PLAYER_IDS:
            is_active = False
        ttl = TTL_DYNAMIC if is_active else TTL_STATIC

        bio_dto = PlayerBioDTO(
            player_id=player_id,
            name=row_dict.get("DISPLAY_FIRST_LAST", "Unknown"),
            position=row_dict.get("POSITION") or "N/A",
            jersey_number=row_dict.get("JERSEY") or "N/A",
            team_name=row_dict.get("TEAM_NAME") or "Free Agent",
            height=convert_height(row_dict.get("HEIGHT")),
            weight=convert_weight(row_dict.get("WEIGHT")),
            draft=format_draft(
                row_dict.get("DRAFT_YEAR"),
                row_dict.get("DRAFT_ROUND"),
                row_dict.get("DRAFT_NUMBER"),
            ),
            college_or_country=row_dict.get("COUNTRY") or row_dict.get("SCHOOL") or "N/A",
            is_active=is_active,
            photo_url=f"https://cdn.nba.com/headshots/nba/latest/1040x760/{player_id}.png",
        )

        if not is_active and self.persist_legacy:
            await self._upsert_player_bio_to_local_db(
                player_id=player_id,
                height=row_dict.get("HEIGHT"),
                weight=row_dict.get("WEIGHT"),
                position=row_dict.get("POSITION"),
                jersey=row_dict.get("JERSEY"),
                college=row_dict.get("COUNTRY") or row_dict.get("SCHOOL"),
            )

        await self.cache.set(cache_key, bio_dto.model_dump(), ttl=ttl)
        return bio_dto

    async def _fetch_career_stats_dict(self, player_id: int) -> dict[str, Any]:
        """Internal helper to fetch career stats dictionary with caching and zero-network offline support."""
        cache_key = self.cache.build_key(player_id, "career_raw")
        cached = await self.cache.get(cache_key)
        if cached:
            return cached


        local_p = self._get_local_player_row(player_id)
        from bot.database.repositories.player import FORCED_RETIRED_PLAYER_IDS
        is_retired = (
            player_id in FORCED_RETIRED_PLAYER_IDS
            or (local_p is not None and not bool(local_p.get("is_active", True)))
            or self._is_player_retired_static(player_id)
        )

        if is_retired and self.prefer_local_history:
            local_gp = local_p.get("gp_career") if local_p else None
            fg_pct = local_p.get("fg_pct") if local_p else None
            fg3_pct = local_p.get("fg3_pct") if local_p else None
            ft_pct = local_p.get("ft_pct") if local_p else None

            if local_p and local_p.get("career_payload"):
                try:
                    import json
                    raw_payload = local_p["career_payload"]
                    payload = json.loads(raw_payload) if isinstance(raw_payload, str) else raw_payload
                    if isinstance(payload, str):
                        payload = json.loads(payload)
                    if isinstance(payload, dict):
                        rs = safe_extract_result_set(payload, target_name="CareerTotalsRegularSeason")
                        seasons_rs = safe_extract_result_set(payload, target_name="SeasonTotalsRegularSeason")

                        has_real_seasons = False
                        if seasons_rs and seasons_rs.get("rowSet"):
                            s_headers = [h.upper() for h in seasons_rs.get("headers", [])]
                            s_idx = s_headers.index("SEASON_ID") if "SEASON_ID" in s_headers else 1
                            real_season_rows = [
                                r for r in seasons_rs["rowSet"]
                                if str(r[s_idx]).strip() and str(r[s_idx]).strip().lower() not in ("career", "tot", "n/a")
                            ]
                            if len(real_season_rows) > 0:
                                has_real_seasons = True

                        if rs and rs.get("rowSet") and has_real_seasons:
                            h_map = {h.upper(): idx for idx, h in enumerate(rs.get("headers", []))}
                            r_row = rs["rowSet"][0]
                            has_valid_pct = False
                            if "FG_PCT" in h_map and r_row[h_map["FG_PCT"]] is not None:
                                if float(r_row[h_map["FG_PCT"]]) > 0:
                                    has_valid_pct = True
                            if not has_valid_pct and (fg_pct is not None or ft_pct is not None):
                                if "FG_PCT" in h_map:
                                    r_row[h_map["FG_PCT"]] = fg_pct
                                if "FG3_PCT" in h_map:
                                    r_row[h_map["FG3_PCT"]] = fg3_pct
                                if "FT_PCT" in h_map:
                                    r_row[h_map["FT_PCT"]] = ft_pct
                                has_valid_pct = True
                            if has_valid_pct or (local_gp and local_gp > 0 and float(local_p.get("pts_career") or 0.0) == 0):
                                await self.cache.set(cache_key, payload, ttl=TTL_STATIC)
                                return payload
                except Exception as exc:
                    logger.warning(
                        "Optional adapter fallback failed: %s", type(exc).__name__
                    )

        def _fetch():
            endpoint = playercareerstats.PlayerCareerStats(
                player_id=player_id,
                headers=NBA_HEADERS,
                timeout=10,
                proxy=self._proxy,
            )
            return endpoint.get_dict()

        try:
            data = await self._execute_with_resilience(_fetch)
        except Exception as exc:
            logger.warning(f"Failed to fetch live career stats for player {player_id}: {exc}")
            if local_p and local_p.get("career_payload"):
                try:
                    import json
                    raw_payload = local_p["career_payload"]
                    payload = json.loads(raw_payload) if isinstance(raw_payload, str) else raw_payload
                    if isinstance(payload, str):
                        payload = json.loads(payload)
                    if isinstance(payload, dict):
                        await self.cache.set(cache_key, payload, ttl=TTL_STATIC if is_retired else TTL_DYNAMIC)
                        return payload
                except Exception as exc:
                    logger.warning(
                        "Optional adapter fallback failed: %s", type(exc).__name__
                    )
            if is_retired and local_p:
                local_gp = local_p.get("gp_career")
                fg_pct = local_p.get("fg_pct")
                fg3_pct = local_p.get("fg3_pct")
                ft_pct = local_p.get("ft_pct")
                if local_gp is not None and local_gp > 0:
                    gp = int(local_gp)
                    pts = float((local_p.get("pts_career") if local_p else 0.0) or 0.0)
                    reb = float((local_p.get("reb_career") if local_p else 0.0) or 0.0)
                    ast = float((local_p.get("ast_career") if local_p else 0.0) or 0.0)

                    if fg_pct is not None or ft_pct is not None or pts == 0:
                        career_headers = [
                            "PLAYER_ID", "LEAGUE_ID", "Team_ID", "GP", "GS", "MIN", "FGM", "FGA",
                            "FG_PCT", "FG3M", "FG3A", "FG3_PCT", "FTM", "FTA", "FT_PCT", "OREB",
                            "DREB", "REB", "AST", "STL", "BLK", "TOV", "PF", "PTS"
                        ]
                        career_row = [
                            player_id, "00", 0, gp, 0, 0.0, 0, 0,
                            fg_pct, 0, 0, fg3_pct, 0, 0, ft_pct, 0,
                            0, reb, ast, 0, 0, 0, 0, pts
                        ]

                        season_headers = [
                            "PLAYER_ID", "SEASON_ID", "LEAGUE_ID", "TEAM_ID", "TEAM_ABBREVIATION",
                            "PLAYER_AGE", "GP", "GS", "MIN", "FGM", "FGA", "FG_PCT", "FG3M", "FG3A",
                            "FG3_PCT", "FTM", "FTA", "FT_PCT", "OREB", "DREB", "REB", "AST", "STL",
                            "BLK", "TOV", "PF", "PTS"
                        ]
                        season_row = [
                            player_id, "Career", "00", 0, "TOT",
                            None, gp, 0, 0.0, 0, 0, fg_pct, 0, 0,
                            fg3_pct, 0, 0, ft_pct, 0, 0, reb, ast, 0,
                            0, 0, 0, pts
                        ]

                        synthesized = {
                            "resultSets": [
                                {"name": "CareerTotalsRegularSeason", "headers": career_headers, "rowSet": [career_row]},
                                {"name": "SeasonTotalsRegularSeason", "headers": season_headers, "rowSet": [season_row]},
                            ]
                        }
                        await self.cache.set(cache_key, synthesized, ttl=TTL_STATIC)
                        return synthesized
            raise
        else:
            # Persistence failure must reach the daemon; stale fallback must
            # not turn a failed database write into a successful sync.
            if self.persist_legacy:
                await self._upsert_player_career_to_local_db(player_id, data)
            await self.cache.set(cache_key, data, ttl=TTL_STATIC if is_retired else TTL_DYNAMIC)
            return data

    async def get_current_season_stats(self, player_id: int) -> PlayerSeasonStatsDTO:
        """Fetch current season statistics or fallback to most recent season."""
        cache_key = self.cache.build_key(player_id, "current_v2")
        cached = await self.cache.get(cache_key)
        if cached:
            return PlayerSeasonStatsDTO.model_validate(cached)

        data = await self._fetch_career_stats_dict(player_id)
        seasons_rs = safe_extract_result_set(data, target_name="SeasonTotalsRegularSeason")

        if not seasons_rs or not seasons_rs.get("rowSet"):
            dto = PlayerSeasonStatsDTO(season="N/A")
            await self.cache.set(cache_key, dto.model_dump(), ttl=TTL_DYNAMIC)
            return dto

        headers = seasons_rs["headers"]
        raw_rows = [dict(zip(headers, r)) for r in seasons_rs["rowSet"]]
        resolved_rows = self._resolve_career_totals(raw_rows)
        latest_row = resolved_rows[-1]

        dto = self._build_season_stats_dto(latest_row)
        await self.cache.set(cache_key, dto.model_dump(), ttl=TTL_DYNAMIC)
        return dto

    async def get_career_stats(self, player_id: int) -> Optional[PlayerCareerStatsDTO]:
        """Read career totals from the primary archive; never query historical API fallbacks."""
        cache_key = self.cache.build_key(player_id, "career_v2")
        cached = await self.cache.get(cache_key)
        if cached:
            return PlayerCareerStatsDTO.model_validate(cached)
        from bot.database.archive_read_repository import get_player_career_stats
        archived = await asyncio.to_thread(get_player_career_stats, player_id)
        if archived is not None:
            await self.cache.set(cache_key, archived.model_dump(), ttl=TTL_STATIC)
        return archived

    async def get_seasons_list(self, player_id: int) -> list[PlayerSeasonSummaryDTO]:
        """Read season rows from the primary archive only."""
        cache_key = self.cache.build_key(player_id, "seasons")
        cached = await self.cache.get(cache_key)
        if cached is not None:
            return [PlayerSeasonSummaryDTO.model_validate(row) for row in cached]
        from bot.database.archive_read_repository import get_player_season_summaries
        archived = await asyncio.to_thread(get_player_season_summaries, player_id)
        if archived is not None:
            await self.cache.set(cache_key, [row.model_dump() for row in archived], ttl=TTL_STATIC)
        return archived or []

    async def get_season_detail(self, player_id: int, season_id: str) -> Optional[PlayerSeasonStatsDTO]:
        """Read an individual historical season from the primary archive only."""
        cache_key = self.cache.build_key(player_id, "season_detail", season_id)
        cached = await self.cache.get(cache_key)
        if cached:
            return PlayerSeasonStatsDTO.model_validate(cached)
        from bot.database.archive_read_repository import get_player_season_detail
        archived = await asyncio.to_thread(get_player_season_detail, player_id, season_id)
        if archived is not None:
            await self.cache.set(cache_key, archived.model_dump(), ttl=TTL_STATIC)
        return archived

    async def get_game_log(
        self,
        player_id: int,
        limit: int = 5,
        season: Optional[str] = None,
        season_type: str = "Regular Season",
    ) -> list[GameLogEntryDTO]:
        """Fetch boxscores for recent games partitioned by regular season or playoffs with fallback to last active season."""
        type_key = ("preseason" if "pre" in season_type.lower() else
                    "playoffs" if "playoff" in season_type.lower() else "regular")
        sub_key = f"{type_key}:{season}" if season else type_key
        cache_key = self.cache.build_key(player_id, "gamelog", sub_key)
        cached = await self.cache.get(cache_key)
        display_limit = max(0, min(limit, 100))
        if cached is not None:
            return [GameLogEntryDTO.model_validate(e) for e in cached][:display_limit]

        st_lower = season_type.lower()
        if "pre" in st_lower:
            type_key = "preseason"
            nba_season_type = "Pre Season"
            badge = "⚡️ PRE"
        elif "playoff" in st_lower:
            type_key = "playoffs"
            nba_season_type = "Playoffs"
            badge = "🏆 ПО"
        else:
            type_key = "regular"
            nba_season_type = "Regular Season"
            badge = "🏀 РЕГ"

        local_p = self._get_local_player_row(player_id)
        from bot.database.repositories.player import FORCED_RETIRED_PLAYER_IDS
        is_retired = (
            player_id in FORCED_RETIRED_PLAYER_IDS
            or (local_p is not None and local_p.get("is_active") is False)
            or self._is_player_retired_static(player_id)
        )
        if is_retired and self.prefer_local_history and season is None:
            return []

        def _fetch(target_season: Optional[str] = None):
            kwargs = {
                "player_id": player_id,
                "season_type_all_star": nba_season_type,
                "headers": NBA_HEADERS,
                "timeout": 10,
                "proxy": self._proxy,
            }
            if target_season:
                kwargs["season"] = target_season
            endpoint = playergamelog.PlayerGameLog(**kwargs)
            return endpoint.get_dict()

        effective_season = season
        rows = []
        headers = []
        try:
            data = await self._execute_with_resilience(lambda: _fetch(effective_season))
            rs = safe_extract_result_set(data, target_name="PlayerGameLog")
            rows = rs.get("rowSet", []) if rs else []
            headers = rs.get("headers", []) if rs else []
        except Exception as exc:
            logger.warning(f"Error fetching game log for player {player_id}: {exc}")
            raise

        # Fallback to last active season if rows are empty and no specific season was requested
        if not rows and season is None and nba_season_type != "Pre Season":
            try:
                career_data = await self._fetch_career_stats_dict(player_id)
                target_table = "SeasonTotalsPostSeason" if nba_season_type == "Playoffs" else "SeasonTotalsRegularSeason"
                seasons_rs = safe_extract_result_set(career_data, target_name=target_table)
                if seasons_rs and seasons_rs.get("rowSet"):
                    c_headers = seasons_rs["headers"]
                    c_rows = [
                        dict(zip(c_headers, r))
                        for r in seasons_rs["rowSet"]
                        if int(dict(zip(c_headers, r)).get("GP") or 0) > 0
                    ]
                    if c_rows:
                        last_active_season = str(c_rows[-1].get("SEASON_ID"))
                        effective_season = last_active_season
                        fallback_data = await self._execute_with_resilience(lambda: _fetch(last_active_season))
                        fb_rs = safe_extract_result_set(fallback_data, target_name="PlayerGameLog")
                        rows = fb_rs.get("rowSet", []) if fb_rs else []
                        headers = fb_rs.get("headers", []) if fb_rs else []
            except Exception as fb_exc:
                logger.warning(f"Fallback career game log fetch failed for player {player_id}: {fb_exc}")
                raise

        entries: list[GameLogEntryDTO] = []
        for r in rows:
            row = dict(zip(headers, r))
            game_id_val = str(row.get("Game_ID") or row.get("GAME_ID") or "")
            # Strict isolation: if regular season requested, ignore any game_id starting with '001' (preseason)
            expected_prefix = {"Regular Season": "002", "Playoffs": "004", "Pre Season": "001"}[nba_season_type]
            if game_id_val and not game_id_val.startswith(expected_prefix):
                continue

            def integer_metric(name):
                value = row.get(name)
                return int(value) if value is not None else None

            if game_id_val.startswith("001") or "pre" in nba_season_type.lower():
                entry_badge = "⚡️ PRE"
                entry_season_type = "Pre Season"
            elif game_id_val.startswith("004") or "playoff" in nba_season_type.lower():
                entry_badge = "🏆 ПО"
                entry_season_type = "Playoffs"
            else:
                entry_badge = badge
                entry_season_type = nba_season_type

            entries.append(
                GameLogEntryDTO(
                    game_id=game_id_val if game_id_val else None,
                    game_date=str(row.get("GAME_DATE") or "N/A"),
                    matchup=str(row.get("MATCHUP") or "N/A"),
                    wl=str(row.get("WL") or "N/A"),
                    min=integer_metric("MIN"),
                    pts=integer_metric("PTS"),
                    reb=integer_metric("REB"),
                    ast=integer_metric("AST"),
                    stl=integer_metric("STL"),
                    blk=integer_metric("BLK"),
                    fg_pct=round(float(row["FG_PCT"]), 3) if row.get("FG_PCT") is not None else None,
                    season_type=entry_season_type,
                    game_badge=entry_badge,
                    season_id=effective_season or str(row.get("SEASON_ID") or ""),
                )
            )
            if len(entries) >= 100:
                break

        ttl = TTL_DYNAMIC if not season or effective_season == _current_season_label() else TTL_STATIC
        await self.cache.set(cache_key, [e.model_dump() for e in entries], ttl=ttl)
        return entries[:display_limit]

    async def get_advanced_stats(self, player_id: int, season: Optional[str] = None) -> PlayerAdvancedStatsDTO:
        """Calculate and compile advanced analytical metrics (TS%, eFG%, PIE, True USG, etc.)."""
        if season is not None and season != _current_season_label():
            from bot.database.archive_read_repository import get_player_archive_advanced
            archived = await asyncio.to_thread(get_player_archive_advanced, player_id, season)
            return archived or PlayerAdvancedStatsDTO(season=season)
        cache_key = self.cache.build_key(player_id, "advanced_v2")
        cached = await self.cache.get(cache_key)
        if cached and "season" in cached:
            return PlayerAdvancedStatsDTO.model_validate(cached)

        data = await self._fetch_career_stats_dict(player_id)
        seasons_rs = safe_extract_result_set(data, target_name="SeasonTotalsRegularSeason")

        if not seasons_rs or not seasons_rs.get("rowSet"):
            dto = PlayerAdvancedStatsDTO()
            await self.cache.set(cache_key, dto.model_dump(), ttl=TTL_DYNAMIC)
            return dto

        # Use latest season metrics for advanced calculations
        headers = seasons_rs["headers"]
        raw_rows = [dict(zip(headers, r)) for r in seasons_rs["rowSet"]]
        resolved_rows = self._resolve_career_totals(raw_rows)
        latest_row = resolved_rows[-1]

        season_label = str(latest_row.get("SEASON_ID", "2024-25"))
        start_year = int(season_label.split("-")[0]) if ("-" in season_label and season_label.split("-")[0].isdigit()) else 2024

        pts = float(latest_row.get("PTS") or 0.0)
        fgm = float(latest_row.get("FGM") or 0.0)
        fga = float(latest_row.get("FGA") or 0.0)
        fg3m = float(latest_row.get("FG3M") or 0.0)
        _fg3a = float(latest_row.get("FG3A") or 0.0)
        fta = float(latest_row.get("FTA") or 0.0)
        ast = float(latest_row.get("AST") or 0.0)
        tov = float(latest_row.get("TOV") or 0.0)

        # True Shooting %: PTS / (2 * (FGA + 0.44 * FTA))
        ts_denominator = 2.0 * (fga + (0.44 * fta))
        ts_pct = (pts / ts_denominator) if ts_denominator > 0 else 0.0

        # Effective Field Goal %: (FGM + 0.5 * FG3M) / FGA
        efg_pct = ((fgm + 0.5 * fg3m) / fga) if fga > 0 else 0.0

        # AST to TOV ratio
        ast_to_tov = (ast / tov) if tov > 0 else (ast if ast > 0 else 0.0)

        # Estimated True Usage and Shot Zone Distribution
        min_total = float(latest_row.get("MIN") or 0.0)
        gp = float(latest_row.get("GP") or 0.0)
        _min_pg = (min_total / gp) if gp > 0 else 0.0
        _fga_pg = (fga / gp) if gp > 0 else 0.0
        _fta_pg = (fta / gp) if gp > 0 else 0.0
        _tov_pg = (tov / gp) if gp > 0 else 0.0

        # Player totals do not contain team possessions or shot locations.
        # Only explicitly supplied USG_PCT is accepted below; true usage is unknown.

        # Impact and On/Off stats (available from 1996 onwards)
        if start_year >= 1996:
            pm_val = latest_row.get("_plus_minus_per_game")
            if pm_val is None and "PLUS_MINUS" in latest_row and latest_row.get("PLUS_MINUS") is not None and gp > 0:
                pm_val = round(float(latest_row["PLUS_MINUS"]) / gp, 1)
            pm_per_game = float(pm_val) if pm_val is not None else None
            on_court_rtg = float(latest_row["_on_court_rtg"]) if latest_row.get("_on_court_rtg") is not None else None
            off_court_rtg = float(latest_row["_off_court_rtg"]) if latest_row.get("_off_court_rtg") is not None else None
            on_off_diff = round(on_court_rtg - off_court_rtg, 1) if (on_court_rtg is not None and off_court_rtg is not None) else None
        else:
            pm_per_game = None
            on_court_rtg = None
            off_court_rtg = None
            on_off_diff = None

        dto = PlayerAdvancedStatsDTO(
            season=season_label,
            ts_pct=round(ts_pct, 3) if all(latest_row.get(f) is not None for f in ("PTS", "FGA", "FTA")) and ts_denominator > 0 else None,
            efg_pct=round(efg_pct, 3) if all(latest_row.get(f) is not None for f in ("FGM", "FG3M", "FGA")) and fga > 0 else None,
            usg_pct=float(latest_row["USG_PCT"]) if latest_row.get("USG_PCT") is not None else None,
            pie_pct=None,
            off_rating=float(latest_row['OFF_RATING']) if latest_row.get('OFF_RATING') is not None else None,
            def_rating=None,
            net_rating=None,
            plus_minus_per_game=pm_per_game,
            ast_to_tov=round(ast_to_tov, 2) if latest_row.get("AST") is not None and latest_row.get("TOV") is not None and tov > 0 else None,
            pie=None,
            true_usage=None,
            paint_pts_pct=None,
            mid_range_pct=None,
            corner_3p_pct=None,
            def_box_plus_minus=None,
            on_court_diff=on_off_diff,
            on_court_net_rating=on_court_rtg,
            off_court_net_rating=off_court_rtg,
            on_off_differential=on_off_diff,
        )

        await self.cache.set(cache_key, dto.model_dump(), ttl=TTL_DYNAMIC)
        return dto

    async def get_team_roster(self, team_id: int, season: Optional[str] = None) -> Optional[TeamRosterDTO]:
        """Fetch active or historical roster of players for an NBA team."""
        target_season = season or _current_season_label()
        is_historical = (season is not None and season != _current_season_label())

        if is_historical:
            cache_key = f"stats:team:{team_id}:roster:{target_season}"
            ttl = TTL_STATIC  # None (permanent cache for completed historical seasons)
        else:
            cache_key = f"stats:team:{team_id}:roster:{target_season}" if season else f"stats:team:{team_id}:roster"
            ttl = TTL_DYNAMIC

        snapshot = await self.cache.get(cache_key, allow_stale=True)
        cached = await self.cache.get(cache_key)
        if cached and cached.get("source") == "nba_api" and cached.get("season") == target_season and cached.get("team_id") == team_id:
            return TeamRosterDTO.model_validate(cached)

        if is_historical:
            try:
                from bot.database.repositories.season_roster import (
                    SeasonRosterRepository,
                )
                from bot.database.session import get_session
                async with get_session() as session:
                    saved = await SeasonRosterRepository(session).get_latest_snapshot(team_id, target_season)
                if saved:
                    return TeamRosterDTO(
                        team_id=saved.team_id, team_name=saved.team_name,
                        team_abbreviation=saved.team_tri, season=saved.season,
                        players=saved.players, fetched_at=saved.fetched_at,
                        source="local_snapshot", is_stale=True,
                    )
            except Exception as exc:
                logger.warning(
                    "Optional adapter fallback failed: %s", type(exc).__name__
                )
            return None

        identity = FranchiseLineageRegistry.get_team_identity(team_id, target_season)

        async def saved_current_snapshot() -> TeamRosterDTO | None:
            if is_historical:
                return None
            try:
                from bot.database.repositories.season_roster import (
                    SeasonRosterRepository,
                )
                from bot.database.session import get_session

                async with get_session() as session:
                    saved = await SeasonRosterRepository(session).get_latest_snapshot(team_id, target_season)
                if saved is None:
                    return None
                return TeamRosterDTO(
                    team_id=team_id, team_name=saved.team_name,
                    team_abbreviation=saved.team_tri, season=target_season,
                    players=saved.players, data_available=True,
                    source="local_snapshot", fetched_at=saved.as_of, is_stale=True,
                )
            except Exception as exc:
                logger.warning("Stored roster lookup failed for %s/%s: %s", team_id, target_season, exc)
                return None

        def _fetch():
            kwargs: dict[str, Any] = {
                "team_id": team_id,
                "headers": NBA_HEADERS,
                "timeout": 10,
                "proxy": self._proxy,
            }
            kwargs["season"] = target_season
            endpoint = commonteamroster.CommonTeamRoster(**kwargs)
            return endpoint.get_dict()

        try:
            data = await self._execute_with_resilience(_fetch)
            rs = safe_extract_result_set(data, target_name="CommonTeamRoster")
        except Exception as exc:
            logger.warning(f"Error fetching common team roster for {team_id}: {exc}")
            rs = None

        if rs is None or not {"PLAYER_ID", "PLAYER"}.issubset(rs.get("headers", [])):
            if (snapshot and snapshot.get("source") == "nba_api" and snapshot.get("season") == target_season
                    and snapshot.get("team_id") == team_id and snapshot.get("fetched_at")):
                return TeamRosterDTO.model_validate(snapshot).model_copy(update={"is_stale": True})
            stored = await saved_current_snapshot()
            if stored is not None:
                return stored
            return TeamRosterDTO(team_id=team_id, team_name=identity.team_name,
                                 team_abbreviation=identity.abbreviation, season=target_season,
                                 data_available=False)

        headers = rs.get("headers", [])
        players: list[RosterPlayerDTO] = []
        season_label = target_season

        for r in rs.get("rowSet", []):
            row = dict(zip(headers, r))
            recorded_season = str(row.get("SEASON") or target_season)
            if recorded_season not in (target_season, target_season[:4]):
                return TeamRosterDTO(team_id=team_id, team_name=identity.team_name,
                                     team_abbreviation=identity.abbreviation, season=target_season, data_available=False)
            players.append(
                RosterPlayerDTO(
                    player_id=int(row.get("PLAYER_ID") or 0),
                    full_name=str(row.get("PLAYER") or "Unknown"),
                    jersey_number=str(row["NUM"]) if row.get("NUM") is not None else "N/A",
                    position=str(row.get("POSITION") or "N/A"),
                    height=convert_height(row.get("HEIGHT")),
                    weight=convert_weight(row.get("WEIGHT")),
                    experience=str(row["EXP"]) if row.get("EXP") is not None else "N/A",
                )
            )

        if not players and not is_historical:
            # An empty live endpoint response is not evidence that the team has no roster.
            stored = await saved_current_snapshot()
            if stored is not None:
                return stored
            return TeamRosterDTO(team_id=team_id, team_name=identity.team_name,
                                 team_abbreviation=identity.abbreviation, season=target_season,
                                 data_available=False)

        dto = TeamRosterDTO(
            team_id=team_id,
            team_name=identity.team_name,
            team_abbreviation=identity.abbreviation,
            season=season_label,
            players=players,
            source="nba_api",
            fetched_at=datetime.now(timezone.utc),
        )
        await self.cache.set(cache_key, dto.model_dump(), ttl=ttl)
        if not is_historical and self.persist_legacy:
            try:
                from bot.database.repositories.season_roster import (
                    SeasonRosterRepository,
                )
                from bot.database.session import get_session
                from bot.schemas.team import TeamRosterSnapshotDTO

                async with get_session() as session:
                    await SeasonRosterRepository(session).save_snapshot(
                        TeamRosterSnapshotDTO(
                            team_id=team_id, team_name=identity.team_name,
                            team_tri=identity.abbreviation, season=target_season,
                            season_type="Regular Season", as_of=dto.fetched_at,
                            fetched_at=dto.fetched_at, source="nba_api_commonteamroster",
                            source_version="runtime", coverage_status="partial",
                            players=players,
                        )
                    )
            except Exception as exc:
                logger.warning("Unable to persist confirmed roster %s/%s: %s", team_id, target_season, exc)
        return dto

    async def get_standings(self, season: Optional[str] = None) -> Optional[LeagueStandingsDTO]:
        """Fetch conference standings for Eastern and Western conferences for current or historical season."""
        now = datetime.now(timezone.utc)
        year = now.year if now.month >= 7 else now.year - 1
        active_season = f"{year}-{(year + 1) % 100:02d}"
        is_historical = season is not None and season != active_season
        cache_key = f"stats:standings:{season}" if season else "stats:standings"
        cached = await self.cache.get(cache_key)
        if cached:
            return LeagueStandingsDTO.model_validate(cached)

        if is_historical:
            from bot.analytics.rules.standings_history import get_historical_standings
            return await asyncio.to_thread(get_historical_standings, season)

        def _fetch():
            kwargs = {
                "headers": NBA_HEADERS,
                "timeout": 10,
                "proxy": self._proxy,
                "season_type": "Regular Season",
            }
            if season:
                kwargs["season"] = season
            endpoint = leaguestandingsv3.LeagueStandingsV3(**kwargs)
            return endpoint.get_dict()

        try:
            data = await self._execute_with_resilience(_fetch)
            rs = safe_extract_result_set(data, target_name="Standings")
        except Exception as exc:
            logger.warning(f"Error fetching standings (season={season}): {exc}")
            rs = None

        if not rs or not rs.get("rowSet"):
            from bot.analytics.rules.standings_history import get_historical_standings
            fallback_dto = get_historical_standings(season) if season else None
            dto = fallback_dto or LeagueStandingsDTO(season=season or _current_season_label())
            ttl = None if is_historical else TTL_STANDINGS
            await self.cache.set(cache_key, dto.model_dump(), ttl=ttl)
            return dto

        headers = rs.get("headers", [])
        east: list[TeamStandingEntryDTO] = []
        west: list[TeamStandingEntryDTO] = []
        unclassified: list[TeamStandingEntryDTO] = []
        season_label = season or _current_season_label()

        for r in rs.get("rowSet", []):
            row = dict(zip(headers, r))
            if row.get("SeasonID") is not None and season is not None:
                raw_season = str(row["SeasonID"])
                response_year = raw_season[1:] if len(raw_season) == 5 else raw_season[:4]
                if response_year != season[:4]:
                    raise StatsServiceUnavailableError("Период ответа standings не совпадает с запросом")
            t_id = int(row.get("TeamID") or 0)
            raw_conf = str(row.get("Conference") or "")
            is_east = "EAST" in raw_conf.upper()
            conf_key = 'East' if is_east else 'West' if 'WEST' in raw_conf.upper() else ''
            season_label = season or str(row.get("SeasonID") or season_label)

            # FranchiseLineageRegistry normalizes team name and tri-code under the era of the season
            if t_id:
                identity = FranchiseLineageRegistry.get_team_identity(t_id, season_label)
                abbr = identity.abbreviation
                full_team_name = identity.team_name
            else:
                abbr = str(row.get("TeamSlug", "")).upper()[:3]
                city = str(row.get("TeamCity") or "")
                name = str(row.get("TeamName") or "")
                full_team_name = f"{city} {name}".strip()

            entry = TeamStandingEntryDTO(
                team_id=t_id,
                team_name=full_team_name,
                abbreviation=abbr,
                conference=conf_key,
                division=row.get('Division') or None,
                rank=int(row.get("PlayoffRank") or row.get("DivisionRank") or 1),
                wins=int(row.get("WINS") or 0),
                losses=int(row.get("LOSSES") or 0),
                win_pct=round(float(row.get("WinPCT") or 0.0), 3),
                games_back=str(row.get("ConferenceGamesBack") or row.get("DivisionGamesBack") or "-"),
                streak=str(row.get("strCurrentStreak") or row.get("CurrentStreak") or "N/A"),
                l10=str(row.get("L10") or "N/A"),
            )

            if is_east:
                east.append(entry)
            elif conf_key == 'West':
                west.append(entry)
            else:
                unclassified.append(entry)

        # Deterministic sorting (-win_pct, -wins, losses) and strict renumbering (1..N) without duplicates
        def _sort_and_renumber(teams: list[TeamStandingEntryDTO]) -> list[TeamStandingEntryDTO]:
            sorted_teams = sorted(teams, key=lambda x: (-x.win_pct, -x.wins, x.losses))
            renumbered: list[TeamStandingEntryDTO] = []
            for idx, tm in enumerate(sorted_teams, start=1):
                renumbered.append(
                    TeamStandingEntryDTO(
                        team_id=tm.team_id,
                        team_name=tm.team_name,
                        abbreviation=tm.abbreviation,
                        conference=tm.conference,
                        division=tm.division,
                        rank=idx,
                        wins=tm.wins,
                        losses=tm.losses,
                        win_pct=tm.win_pct,
                        games_back=tm.games_back,
                        streak=tm.streak,
                        l10=tm.l10,
                    )
                )
            return renumbered

        east = _sort_and_renumber(east)
        west = _sort_and_renumber(west)

        dto = LeagueStandingsDTO(east=east, west=west, unclassified=unclassified, season=season_label)
        ttl = None if is_historical else TTL_STANDINGS
        await self.cache.set(cache_key, dto.model_dump(), ttl=ttl)
        return dto

    async def get_playoffs_summary(self, season: str) -> SeasonPlayoffsSummaryDTO:
        """Fetch playoffs summary and bracket series for a specific season."""
        clean_season = str(season).strip()
        cache_key = f"stats:playoffs:{clean_season}"
        cached = await self.cache.get(cache_key)
        if cached:
            return SeasonPlayoffsSummaryDTO.model_validate(cached)

        from bot.analytics.rules.playoffs_history import build_playoffs_summary
        dto = build_playoffs_summary(season=clean_season)

        try:
            start_yr = int(clean_season.split("-")[0]) if "-" in clean_season else int(clean_season[:4])
        except Exception:
            start_yr = 2000
        is_completed = start_yr < 2026
        ttl = None if is_completed else TTL_STANDINGS
        await self.cache.set(cache_key, dto.model_dump(), ttl=ttl)
        return dto

    async def get_team_stats(self, team_id: int, season: Optional[str] = None) -> Optional[TeamAdvancedStatsDTO]:
        """Fetch advanced metrics (Pace, ORTG, DRTG, Net Rating, ranks) for a team with preseason isolation."""
        target_season = season or _current_season_label()
        cache_key = f"stats:team:{team_id}:stats:{target_season}"
        cached = await self.cache.get(cache_key)
        if cached:
            if isinstance(cached, TeamAdvancedStatsDTO):
                return cached
            return TeamAdvancedStatsDTO.model_validate(cached)

        # Check league ratings first
        league_ratings = await self.get_league_team_ratings(target_season)
        for t in league_ratings:
            if t.team_id == team_id:
                await self.cache.set(cache_key, t.model_dump(), ttl=TTL_DYNAMIC)
                return t

        # Historical ratings must already exist in the primary DB. Do not return
        # identity-based placeholders or zero-valued synthetic statistics.
        if target_season != _current_season_label():
            return None

        team_info = FranchiseLineageRegistry.get_team_identity(team_id, target_season)
        abbr = team_info.abbreviation or TEAM_ID_TO_ABBR.get(team_id, "NBA")
        team_name = team_info.team_name or f"{abbr} Basketball Club"

        # Detect if current active season 2026-27 has 0 regular season games played
        is_preseason_empty = False
        if target_season == _current_season_label():
            try:
                standings = await self.get_standings()
                all_teams = standings.east + standings.west
                total_regular_games = sum((t.wins + t.losses) for t in all_teams)
                if total_regular_games == 0:
                    is_preseason_empty = True
            except Exception:
                is_preseason_empty = True

        dto = TeamAdvancedStatsDTO(
            team_id=team_id,
            team_name=team_name,
            team_abbreviation=abbr,
            pace=0.0,
            ortg=0.0,
            drtg=0.0,
            net_rating=0.0,
            pace_rank=0,
            ortg_rank=0,
            drtg_rank=0,
            pts_per_game=0.0,
            opp_pts_per_game=0.0,
            is_preseason_empty=is_preseason_empty,
            season=target_season,
        )

        await self.cache.set(cache_key, dto.model_dump(), ttl=TTL_DYNAMIC)
        return dto

    @staticmethod
    def _format_sync_time(dt: Union[datetime, str]) -> str:
        """Format timestamp into a user-friendly MSK time string."""
        if isinstance(dt, str):
            try:
                dt = datetime.fromisoformat(dt)
            except Exception:
                return dt
        msk_tz = timezone(timedelta(hours=3))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        dt_msk = dt.astimezone(msk_tz)
        return f"{dt_msk.strftime('%d.%m %H:%M')} МСК"

    async def _load_last_ratings_sync_time(self, target_season: str) -> None:
        """Load last updated timestamp from SQLite repository for team ratings."""
        try:
            from bot.database.repositories.team_ratings_repository import (
                TeamRatingsRepository,
            )
            from bot.database.session import get_session
            async with get_session() as session:
                repo = TeamRatingsRepository(session)
                last_dt = await repo.get_last_updated(target_season)
                if last_dt:
                    self.last_ratings_sync_time = self._format_sync_time(last_dt)
        except Exception as exc:
            logger.warning("Optional adapter fallback failed: %s", type(exc).__name__)

    async def _fetch_and_persist_team_ratings(self, target_season: str) -> list[TeamAdvancedStatsDTO]:
        """Fetch fresh team estimated metrics or compute historical ratings, persist to SQLite and update cache."""
        if target_season != _current_season_label():
            # Historical season (1946–2026)
            from bot.analytics.rules.team_ratings_history import (
                calculate_historical_team_ratings,
            )
            results = calculate_historical_team_ratings(target_season)
            if results:
                try:
                    from bot.database.repositories.team_ratings_repository import (
                        TeamRatingsRepository,
                    )
                    from bot.database.session import get_session
                    async with get_session() as session:
                        repo = TeamRatingsRepository(session)
                        if self.persist_legacy:
                            await repo.save_ratings(results, season=target_season)
                        logger.info(f"Persisted {len(results)} historical team ratings for {target_season}")
                except Exception as exc:
                    logger.debug(f"Could not persist historical ratings to SQLite: {exc}")

                cache_key = f"stats:league_team_ratings:{target_season}"
                ttl = self.cache.calculate_team_ratings_ttl(target_season)
                await self.cache.set(cache_key, [d.model_dump() for d in results], ttl=ttl)
                return results

        # Active season 2026-27: verify if regular season has started
        is_preseason_empty = False
        try:
            standings = await self.get_standings()
            all_teams = standings.east + standings.west
            total_regular_games = sum((t.wins + t.losses) for t in all_teams)
            if all_teams and total_regular_games == 0:
                is_preseason_empty = True
        except Exception as exc:
            logger.debug(f"Could not verify standings for preseason check: {exc}")

        if is_preseason_empty:
            logger.info("🏀 Preseason active for 2026-27: 0 regular season games played. Suppressing old baseline.")
            return []

        teams_data: dict[int, dict[str, Any]] = {}
        fetch_error: Optional[Exception] = None

        def _fetch():
            endpoint = teamestimatedmetrics.TeamEstimatedMetrics(
                season=target_season,
                headers=NBA_HEADERS,
                timeout=10,
                proxy=self._proxy,
            )
            return endpoint.get_dict()

        try:
            data = await self._execute_with_resilience(_fetch)
            rs = safe_extract_result_set(data, target_name="TeamEstimatedMetrics")
            headers = rs.get("headers", [])
            rows = rs.get("rowSet", [])
            for r in rows:
                row_dict = dict(zip(headers, r))
                tid = int(row_dict.get("TEAM_ID") or 0)
                if tid > 0:
                    teams_data[tid] = row_dict
        except Exception as exc:
            fetch_error = exc
            logger.warning(
                f"Failed to fetch live team estimated metrics for {target_season}: {exc}. "
                "Engaging Circuit Breaker graceful degradation."
            )

        # Circuit Breaker / Network failure Graceful Degradation: fallback to SQLite snapshot
        if fetch_error is not None:
            self.is_ratings_fallback = True
            try:
                from bot.database.repositories.team_ratings_repository import (
                    TeamRatingsRepository,
                )
                from bot.database.session import get_session
                async with get_session() as session:
                    repo = TeamRatingsRepository(session)
                    db_ratings = await repo.get_by_season(target_season)
                    if db_ratings and len(db_ratings) >= 30:
                        dtos = [r.to_dto() if hasattr(r, "to_dto") else r for r in db_ratings]
                        last_updated = await repo.get_last_updated(target_season)
                        if last_updated:
                            self.last_ratings_sync_time = self._format_sync_time(last_updated)
                        logger.info(
                            f"🛡 Graceful degradation: served {len(dtos)} team ratings from SQLite snapshot "
                            f"(last sync: {self.last_ratings_sync_time})."
                        )
                        return dtos
            except Exception as db_exc:
                logger.warning(f"Failed to load SQLite fallback team ratings: {db_exc}")

        results: list[TeamAdvancedStatsDTO] = []
        if teams_data:
            for tid, row in teams_data.items():
                team_info = FranchiseLineageRegistry.get_team_identity(tid, target_season)
                abbr = team_info.abbreviation or TEAM_ID_TO_ABBR.get(tid, "NBA")
                team_name = str(row.get("TEAM_NAME") or team_info.team_name or f"{abbr} Basketball Club")

                pace = float(row.get("E_PACE") or 0.0)
                ortg = float(row.get("E_OFF_RATING") or 0.0)
                drtg = float(row.get("E_DEF_RATING") or 0.0)
                net_rating = float(row.get("E_NET_RATING") or round(ortg - drtg, 1))
                pace_rank = int(row.get("E_PACE_RANK") or 0)
                ortg_rank = int(row.get("E_OFF_RATING_RANK") or 0)
                drtg_rank = int(row.get("E_DEF_RATING_RANK") or 0)
                ppg = float(row.get("PTS") or 0.0)
                opp_ppg = float(row.get("OPP_PTS") or 0.0)

                dto = TeamAdvancedStatsDTO(
                    team_id=tid,
                    team_name=team_name,
                    team_abbreviation=abbr,
                    pace=round(pace, 1),
                    ortg=round(ortg, 1),
                    drtg=round(drtg, 1),
                    net_rating=round(net_rating, 1),
                    pace_rank=pace_rank,
                    ortg_rank=ortg_rank,
                    drtg_rank=drtg_rank,
                    pts_per_game=round(ppg, 1),
                    opp_pts_per_game=round(opp_ppg, 1),
                    is_preseason_empty=is_preseason_empty,
                    season=target_season,
                )
                results.append(dto)

        # Recalculate ranks if API didn't provide valid ranks
        has_ranks = all(r.ortg_rank and r.ortg_rank > 0 for r in results)
        if not has_ranks and results:
            by_ortg = sorted(results, key=lambda x: (-(x.ortg or 0.0)))
            for rk, item in enumerate(by_ortg, 1):
                item.ortg_rank = rk
            by_drtg = sorted(results, key=lambda x: (x.drtg or 999.0))
            for rk, item in enumerate(by_drtg, 1):
                item.drtg_rank = rk
            by_pace = sorted(results, key=lambda x: (-(x.pace or 0.0)))
            for rk, item in enumerate(by_pace, 1):
                item.pace_rank = rk

        # Persist to SQLite if fetch succeeded or baseline
        if teams_data:
            self.is_ratings_fallback = False
            now_dt = datetime.now(timezone.utc)
            self.last_ratings_sync_time = self._format_sync_time(now_dt)
            try:
                from bot.database.repositories.team_ratings_repository import (
                    TeamRatingsRepository,
                )
                from bot.database.session import get_session
                async with get_session() as session:
                    repo = TeamRatingsRepository(session)
                    if self.persist_legacy:
                        await repo.save_ratings(results, season=target_season)
                    logger.info(f"Successfully persisted {len(results)} team ratings to SQLite for {target_season}")
            except Exception as exc:
                logger.warning(f"Failed to persist team ratings to SQLite: {exc}")
        elif fetch_error:
            self.is_ratings_fallback = True
            if not self.last_ratings_sync_time:
                self.last_ratings_sync_time = "Офлайн-база"
        else:
            self.is_ratings_fallback = False

        cache_key = f"stats:league_team_ratings:{target_season}"
        ttl = self.cache.calculate_team_ratings_ttl(target_season)

        await self.cache.set(cache_key, [d.model_dump() for d in results], ttl=ttl)
        return results

    async def get_league_team_ratings(
        self,
        season: Optional[str] = None,
        force_refresh: bool = False,
    ) -> list[TeamAdvancedStatsDTO]:
        """Fetch league-wide team offensive and defensive ratings from local SQLite under Zero Runtime Math Rule."""
        target_season = season or _current_season_label()
        cache_key = f"stats:league_team_ratings:{target_season}"
        ttl = self.cache.calculate_team_ratings_ttl(target_season)

        # A forced live refresh must not return the previous SQLite snapshot first.
        if force_refresh and target_season == _current_season_label():
            return await self._fetch_and_persist_team_ratings(target_season)

        # 1. In-memory / Redis cache check (sub-millisecond)
        if not force_refresh:
            cached_val = None
            if hasattr(self.cache, "get"):
                cached_val = await self.cache.get(cache_key)

            if cached_val is not None and isinstance(cached_val, list):
                if not self.last_ratings_sync_time and self._ratings_sync_checked_value is not cached_val:
                    await self._load_last_ratings_sync_time(target_season)
                    # Cache absence for this exact value, not forever per season.
                    # A replacement entry gets its own metadata lookup.
                    self._ratings_sync_checked_value = cached_val
                return [TeamAdvancedStatsDTO.model_validate(item) for item in cached_val]

        # 2. Local SQLite lookup (Zero-Network I/O, < 1ms)
        try:
            from bot.database.repositories.team_ratings_repository import (
                TeamRatingsRepository,
            )
            from bot.database.session import get_session
            async with get_session() as session:
                repo = TeamRatingsRepository(session)
                db_ratings = await repo.get_by_season(target_season)
                if db_ratings:
                    dtos = [r.to_dto() if hasattr(r, "to_dto") else r for r in db_ratings]
                    last_updated = await repo.get_last_updated(target_season)
                    if last_updated:
                        self.last_ratings_sync_time = self._format_sync_time(last_updated)
                    if force_refresh:
                        self.is_ratings_fallback = True
                    await self.cache.set(cache_key, [d.model_dump() for d in dtos], ttl=ttl)
                    return dtos
        except Exception as exc:
            logger.debug(f"SQLite team ratings lookup error: {exc}")

        # 4. Fallback to pre-computed JSON dataset for historical seasons (Zero Runtime Math)
        from bot.analytics.rules.team_ratings_history import (
            calculate_historical_team_ratings,
        )
        precalculated = calculate_historical_team_ratings(target_season)
        if precalculated:
            try:
                from bot.database.repositories.team_ratings_repository import (
                    TeamRatingsRepository,
                )
                from bot.database.session import get_session
                async with get_session() as session:
                    repo = TeamRatingsRepository(session)
                    if self.persist_legacy:
                        await repo.save_ratings(precalculated, season=target_season)
            except Exception as exc:
                logger.warning(
                    "Optional adapter fallback failed: %s", type(exc).__name__
                )
            await self.cache.set(cache_key, [d.model_dump() for d in precalculated], ttl=ttl)
            return precalculated

        # 5. Preseason isolation for 2026-27: 0 regular season games played
        return []

    async def refresh_league_team_ratings(self, season: Optional[str] = None) -> list[TeamAdvancedStatsDTO]:
        """Force refresh league team ratings from API, persist to SQLite and warm cache."""
        target_season = season or _current_season_label()
        return await self.get_league_team_ratings(season=target_season, force_refresh=True)

    async def get_historical_all_nba(self, season: str) -> list[AllNBATeamDTO]:
        """Fetch All-NBA 1st and 2nd teams for a specific historical season."""
        cache_key = f"stats:archive:all_nba:{season}"
        cached = await self.cache.get(cache_key)
        if cached:
            return [AllNBATeamDTO.model_validate(t) for t in cached]

        # Historical static registries are not a data source. Until the archive
        # table is wired, an uncovered season is intentionally empty.
        from bot.analytics.rules.all_nba_history import get_historical_all_nba_roster
        teams = await asyncio.to_thread(get_historical_all_nba_roster, season)

        # Permanent caching for historical data (ttl=None)
        await self.cache.set(cache_key, [t.model_dump() for t in teams], ttl=TTL_STATIC)
        return teams

    async def get_all_star_game_summary(self, season: str) -> AllStarGameSummaryDTO:
        """Fetch All-Star Game boxscore summary, MVP, and rosters."""
        cache_key = f"stats:archive:all_star:{season}"
        cached = await self.cache.get(cache_key)
        if cached:
            return AllStarGameSummaryDTO.model_validate(cached)

        from bot.analytics.rules.all_star_history import get_all_star_summary
        summary = await asyncio.to_thread(get_all_star_summary, season)

        # Permanent caching for historical data (ttl=None)
        await self.cache.set(cache_key, summary.model_dump(), ttl=None)
        return summary

    async def get_draft_history(self, season: str) -> Optional[SeasonDraftDTO]:
        """Read NBA/BAA draft rows from the primary archive only."""
        cache_key = f"stats:draft:{season}"
        cached = await self.cache.get(cache_key)
        if cached:
            return SeasonDraftDTO.model_validate(cached) if isinstance(cached, dict) else cached
        from bot.analytics.rules.draft_history import get_historical_draft
        archived = get_historical_draft(season)
        if archived is not None:
            await self.cache.set(cache_key, archived.model_dump(), ttl=TTL_STATIC)
        return archived
