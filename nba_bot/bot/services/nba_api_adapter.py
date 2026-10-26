import asyncio
import logging
import re
import time
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Final, Optional, Union

from nba_api.stats.endpoints import (
    boxscoretraditionalv2,
    commonplayerinfo,
    commonteamroster,
    leaguestandingsv3,
    playercareerstats,
    playergamelog,
    scoreboardv2,
    scoreboardv3,
    teamestimatedmetrics,
)

from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry
from bot.config import config
from bot.database.adapter_history_reads import (
    get_local_player_draft_info,
    get_local_player_row,
)
from bot.schemas.archive import (
    AllNBATeamDTO,
    AllStarGameSummaryDTO,
    SeasonDraftDTO,
    SeasonPlayoffsSummaryDTO,
)
from bot.schemas.scoreboard import (
    GameBoxScoreDTO,
    GameScoreEntryDTO,
    GameStatus,
    ScoreboardDTO,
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
from bot.services.cache_service import (
    CacheService,
    calculate_boxscore_ttl,
    calculate_scoreboard_ttl,
)
from bot.services.nba_response_parsers import TEAM_ID_TO_ABBR as TEAM_ID_TO_ABBR
from bot.services.nba_response_parsers import (
    _parse_cdn_periods,
    build_season_stats_dto,
    format_game_clock,
    parse_modern_boxscore,
    resolve_career_totals,
)
from bot.services.nba_response_parsers import (
    format_iso_minutes as format_iso_minutes,
)
from bot.services.nba_response_parsers import (
    safe_extract_result_set as safe_extract_result_set,
)

logger = logging.getLogger(__name__)


def parse_game_start_time(date_str: str, status_text: str) -> tuple[Optional[datetime], Optional[str]]:
    """Compatibility facade for confirmed Eastern start conversion."""
    from bot.domain.game_time import MOSCOW, parse_eastern_start

    start = parse_eastern_start(date_str, status_text)
    return (start, start.astimezone(MOSCOW).strftime("%H:%M МСК")) if start is not None else (None, None)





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


NBA_HEADERS: Final[dict[str, str]] = {
    "Host": "stats.nba.com",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.5",
    "Accept-Encoding": "gzip, deflate, br",
    "Referer": "https://www.nba.com/",
    "Origin": "https://www.nba.com",
    "Connection": "keep-alive",
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-site",
}





def _current_season_label() -> str:
    # Lazy import avoids the provider/adapter startup cycle.
    from bot.schemas.operations import current_season
    return current_season()


class NBAApiAdapter(BaseStatsProvider):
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
        from bot.services.stats_live import install_checked_stats_session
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

    def cdn_backpressure(self):
        """Expose the remaining transport pause without attempting another request."""
        import math

        from bot.services.source_policy import SourceBackpressure
        remaining = math.ceil(self._cdn_blocked_until - time.time())
        return SourceBackpressure(self._cdn_blocked_status, remaining, attempted=False, origin="nba_cdn") if remaining > 0 else None

    async def _execute_cdn(self, callable_):
        from bot.services.source_policy import SourceBackpressure
        async with self._cdn_semaphore:
            pressure = self.cdn_backpressure()
            if pressure is not None:
                raise pressure
            wait = .5-(time.time()-self._cdn_last_request)
            if wait > 0:
                await asyncio.sleep(wait)
            self._cdn_last_request=time.time()
            import inspect
            task=asyncio.create_task(callable_() if inspect.iscoroutinefunction(callable_)
                                     else asyncio.to_thread(callable_))
            try:
                return await asyncio.shield(task)
            except asyncio.CancelledError:
                await asyncio.gather(task,return_exceptions=True)
                raise
            except SourceBackpressure as exc:
                self._cdn_blocked_until=time.time()+exc.retry_seconds
                self._cdn_blocked_status = exc.status
                exc.origin = "nba_cdn"
                raise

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

    async def _fetch_box_score_team_pts(
        self, game_id: str, home_team_id: int, away_team_id: int
    ) -> tuple[Optional[int], Optional[int]]:
        """Fallback to fetch real-time team PTS from BoxScoreTraditionalV2 TeamStats for a live game."""
        try:
            def _fetch_bs():
                return boxscoretraditionalv2.BoxScoreTraditionalV2(
                proxy=self._proxy,
                    game_id=game_id,
                    headers=NBA_HEADERS,
                    timeout=10,
                ).get_dict()

            bs_data = await self._execute_with_resilience(_fetch_bs)
            ts_set = safe_extract_result_set(bs_data, "TeamStats")
            ts_headers = ts_set.get("headers", [])
            ts_rows = ts_set.get("rowSet", [])
            if "TEAM_ID" in ts_headers and "PTS" in ts_headers:
                t_idx = ts_headers.index("TEAM_ID")
                p_idx = ts_headers.index("PTS")
                h_score, a_score = None, None
                for r in ts_rows:
                    tid = int(r[t_idx])
                    raw_p = r[p_idx]
                    if raw_p is not None and str(raw_p).strip().lstrip('-').isdigit():
                        p_val = int(raw_p)
                        if tid == home_team_id:
                            h_score = p_val
                        elif tid == away_team_id:
                            a_score = p_val
                return h_score, a_score
        except Exception as e:
            logger.debug(f"Box score fallback failed for game {game_id}: {e}")
        return None, None

    @staticmethod
    def _format_cdn_game_clock(
        raw_clock: Optional[str],
        period: int,
        status_text: str,
        status_id: int = 1,
    ) -> Optional[str]:
        return format_game_clock(raw_clock, period, status_text, status_id)

    async def _fetch_cdn_live_scoreboard(self) -> dict[str, dict[str, Any]]:
        """Fetch real-time live game scores directly from official NBA CDN Live JSON endpoint.

        URL: https://cdn.nba.com/static/json/liveData/scoreboard/todaysScoreboard_00.json
        Returns mapping: game_id -> {home_score, away_score, game_clock, period, status_id, status_text, home_periods, away_periods, home_ot, away_ot}
        """
        async def _get():
            from bot.services.live_cdn import fetch_json
            return await fetch_json("https://cdn.nba.com/static/json/liveData/scoreboard/todaysScoreboard_00.json")

        try:
            data = await self._execute_cdn(_get)
            if not data:
                return {}
            from bot.services.source_observation import observe_response
            observe_response("nba_cdn_scoreboard", data)
            sb = data.get("scoreboard", {})
            if not isinstance(sb.get("games"), list):
                raise ValueError("CDN scoreboard games list is missing")
            self._cdn_board_date = str(sb.get("gameDate") or "")[:10]
            games_raw = sb.get("games", [])
            live_map: dict[str, dict[str, Any]] = {}
            for g in games_raw:
                gid = str(g.get("gameId") or "")
                if not gid:
                    continue
                ht = g.get("homeTeam", {})
                at = g.get("awayTeam", {})
                h_score = int(ht.get("score") or 0)
                a_score = int(at.get("score") or 0)
                status_id = int(g.get("gameStatus") or 1)
                status_text = str(g.get("gameStatusText") or "").strip()
                period = int(g.get("period") or 0)
                clock = self._format_cdn_game_clock(str(g.get("gameClock") or ""), period, status_text, status_id)
                h_periods, h_ot = _parse_cdn_periods(ht.get("periods") or [])
                a_periods, a_ot = _parse_cdn_periods(at.get("periods") or [])
                live_map[gid] = {
                    "home_team_id": int(ht.get("teamId") or 0),
                    "away_team_id": int(at.get("teamId") or 0),
                    "home_team_name": " ".join(filter(None, (ht.get("teamCity"), ht.get("teamName")))),
                    "away_team_name": " ".join(filter(None, (at.get("teamCity"), at.get("teamName")))),
                    "home_team_tri": ht.get("teamTricode") or "",
                    "away_team_tri": at.get("teamTricode") or "",
                    "start_time_utc": g.get("gameTimeUTC"),
                    "home_score": h_score,
                    "away_score": a_score,
                    "game_clock": clock,
                    "period": period,
                    "status_id": status_id,
                    "status_text": status_text,
                    "home_periods": h_periods,
                    "away_periods": a_periods,
                    "home_ot": h_ot,
                    "away_ot": a_ot,
                }
            if live_map:
                logger.info(f"[CDN LIVE] Successfully fetched {len(live_map)} games from CDN Live endpoint.")
            return live_map
        except Exception as exc:
            logger.warning("[CDN LIVE] Parse/fetch failed: %s", type(exc).__name__)
            return {}

    async def _fetch_scoreboard_v3_scores(self, game_date: str) -> dict[str, dict[str, Any]]:
        """Fetch game scores and status via official ScoreboardV3 endpoint (resilient fallback)."""
        def _get_v3():
            return scoreboardv3.ScoreboardV3(
                proxy=self._proxy,
                game_date=game_date,
                headers=NBA_HEADERS,
                timeout=10,
            ).get_dict()

        try:
            data = await self._execute_with_resilience(_get_v3)
            games_raw = data.get("scoreboard", {}).get("games", [])
            v3_map: dict[str, dict[str, Any]] = {}
            for g in games_raw:
                gid = str(g.get("gameId") or "")
                if not gid:
                    continue
                ht = g.get("homeTeam", {})
                at = g.get("awayTeam", {})
                h_score = int(ht.get("score") or 0)
                a_score = int(at.get("score") or 0)
                status_id = int(g.get("gameStatus") or 1)
                status_text = str(g.get("gameStatusText") or "").strip()
                period = int(g.get("period") or 0)
                clock = self._format_cdn_game_clock(str(g.get("gameClock") or ""), period, status_text, status_id)
                h_periods, h_ot = _parse_cdn_periods(ht.get("periods") or [])
                a_periods, a_ot = _parse_cdn_periods(at.get("periods") or [])
                v3_map[gid] = {
                    "home_score": h_score,
                    "away_score": a_score,
                    "game_clock": clock,
                    "period": period,
                    "status_id": status_id,
                    "status_text": status_text,
                    "home_periods": h_periods,
                    "away_periods": a_periods,
                    "home_ot": h_ot,
                    "away_ot": a_ot,
                }
            if v3_map:
                logger.info(f"[SCOREBOARD V3] Successfully fetched {len(v3_map)} games from ScoreboardV3 for {game_date}.")
            return v3_map
        except Exception as exc:
            logger.warning(f"[SCOREBOARD V3] Failed to fetch ScoreboardV3 for {game_date}: {exc}")
            return {}

    async def fetch_scoreboard_cdn(self, game_date: str) -> Optional[ScoreboardDTO]:
        """Background primary for today's tabloid, independent of stats.nba.com."""
        from zoneinfo import ZoneInfo
        day = datetime.now(ZoneInfo("America/New_York")).date()
        if game_date not in (day.isoformat(), (day - timedelta(days=1)).isoformat()):
            return None
        self._cdn_board_date = None
        rows = await self._fetch_cdn_live_scoreboard()
        if self._cdn_board_date != game_date:
            logger.info("[CDN DATE] requested=%s actual=%s", game_date, self._cdn_board_date)
            return None
        games = []
        for gid, row in rows.items():
            status = {1: GameStatus.SCHEDULED, 2: GameStatus.LIVE, 3: GameStatus.FINAL}.get(row["status_id"])
            if status is None or not row["home_team_id"] or not row["away_team_id"]:
                raise StatsServiceUnavailableError("Некорректное табло NBA CDN")
            games.append(GameScoreEntryDTO(game_id=gid,
                home_team_id=row["home_team_id"], away_team_id=row["away_team_id"],
                home_team_name=row["home_team_name"], away_team_name=row["away_team_name"],
                home_team_tri=row["home_team_tri"], away_team_tri=row["away_team_tri"],
                home_score=row["home_score"] if status != GameStatus.SCHEDULED else None,
                away_score=row["away_score"] if status != GameStatus.SCHEDULED else None,
                status=status, game_clock=row["game_clock"], start_time_utc=row["start_time_utc"],
                home_periods=row["home_periods"], away_periods=row["away_periods"],
                home_ot=row["home_ot"], away_ot=row["away_ot"]))
        return ScoreboardDTO(date_str=game_date, games=games)

    async def _get_scoreboard_stats(self, game_date: Optional[str] = None) -> ScoreboardDTO:
        """V3 first, bounded V2 fallback, with no nested CDN or per-game calls."""
        from zoneinfo import ZoneInfo

        from bot.services.source_policy import SourceBackpressure
        from bot.services.stats_live import StatsLiveClient, parse_stats_board
        target = game_date or datetime.now(ZoneInfo("America/New_York")).date().isoformat()
        datetime.strptime(target, "%Y-%m-%d")
        try:
            raw = await self._execute_with_resilience(lambda: StatsLiveClient().fetch(
                "scoreboardv3", {"GameDate": target, "LeagueID": "00"},
                headers=NBA_HEADERS, proxy=self._proxy))
            return parse_stats_board(raw, target)
        except SourceBackpressure:
            raise
        except (ValueError, StatsServiceUnavailableError) as exc:
            logger.warning("[SCOREBOARD FALLBACK] date=%s error=%s", target, type(exc).__name__)
        raw = await self._execute_with_resilience(lambda: scoreboardv2.ScoreboardV2(
            game_date=target, headers=NBA_HEADERS, proxy=self._proxy, timeout=10).get_dict())
        header = safe_extract_result_set(raw, "GameHeader")
        line = safe_extract_result_set(raw, "LineScore")
        if not header.get("headers") or not line.get("headers"):
            raise StatsServiceUnavailableError("Unconfirmed V2 scoreboard response")
        lines = {(str(row["GAME_ID"]), int(row["TEAM_ID"])): row
                 for row in (dict(zip(line["headers"], values)) for values in line["rowSet"])}
        games = []
        for values in header["rowSet"]:
            row = dict(zip(header["headers"], values))
            if str(row.get("GAME_DATE_EST", ""))[:10] != target:
                raise ValueError("V2 scoreboard date mismatch")
            gid = str(row["GAME_ID"])
            hid, aid = int(row["HOME_TEAM_ID"]), int(row["VISITOR_TEAM_ID"])
            if hid == aid:
                raise ValueError("duplicate V2 scoreboard teams")
            home, away = lines[(gid, hid)], lines[(gid, aid)]
            status = {1: GameStatus.SCHEDULED, 2: GameStatus.LIVE, 3: GameStatus.FINAL}[int(row["GAME_STATUS_ID"])]
            status_text = str(row.get("GAME_STATUS_TEXT") or "")
            period = int(row.get("LIVE_PERIOD") or 0)
            if status == GameStatus.SCHEDULED and period > 0 and re.search(r"\b(Q[1-4]|OT|Halftime)\b", status_text, re.I):
                status = GameStatus.LIVE
            def observed_periods(team):
                count = 4 if status == GameStatus.FINAL else min(period, 4)
                return [int(team[f"PTS_QTR{i}"]) for i in range(1, count + 1)
                        if team.get(f"PTS_QTR{i}") is not None]
            hp, ap = observed_periods(home), observed_periods(away)
            ho = [int(home[f"PTS_OT{i}"]) for i in range(1, 11) if home.get(f"PTS_OT{i}") not in (None, 0)]
            ao = [int(away[f"PTS_OT{i}"]) for i in range(1, 11) if away.get(f"PTS_OT{i}") not in (None, 0)]
            def observed_score(team, periods, overtime):
                raw_score = team.get("PTS")
                total = sum(periods) + sum(overtime)
                return total if raw_score in (None, 0) and total > 0 else raw_score

            from bot.domain.game_time import parse_eastern_start

            start = (
                parse_eastern_start(target, status_text)
                if status == GameStatus.SCHEDULED
                else None
            )
            games.append(GameScoreEntryDTO(game_id=gid, status=status, start_time_utc=start,
                home_team_id=hid, away_team_id=aid,
                home_team_name=str(home.get("TEAM_CITY_NAME") or home["TEAM_ABBREVIATION"]),
                away_team_name=str(away.get("TEAM_CITY_NAME") or away["TEAM_ABBREVIATION"]),
                home_team_tri=home["TEAM_ABBREVIATION"], away_team_tri=away["TEAM_ABBREVIATION"],
                home_score=observed_score(home, hp, ho) if status != GameStatus.SCHEDULED else None,
                away_score=observed_score(away, ap, ao) if status != GameStatus.SCHEDULED else None,
                home_periods=hp, away_periods=ap, home_ot=ho, away_ot=ao, game_clock=status_text))
        return ScoreboardDTO(date_str=target, games=games)

    async def get_scoreboard(self, game_date: Optional[str] = None) -> ScoreboardDTO:
        """Fetch daily games scoreboard with dynamic adaptive TTL caching."""
        if self.live_source_mode == "stats_only":
            return await self._get_scoreboard_stats(game_date)
        if not game_date:
            try:
                from zoneinfo import ZoneInfo
                now_et = datetime.now(ZoneInfo("America/New_York"))
            except Exception:
                now_et = datetime.now(timezone(timedelta(hours=-5)))
            target_date = now_et.strftime("%Y-%m-%d")
        else:
            target_date = game_date

        cache_key = f"stats:scoreboard:{target_date}"
        cached = await self.cache.get(cache_key)
        if cached:
            if isinstance(cached, ScoreboardDTO):
                return cached
            return ScoreboardDTO.model_validate(cached)

        def _fetch():
            return scoreboardv2.ScoreboardV2(
                proxy=self._proxy,
                game_date=target_date,
                headers=NBA_HEADERS,
                timeout=10,
            ).get_dict()

        try:
            raw_data = await self._execute_with_resilience(_fetch)
        except Exception as e:
            logger.warning(f"Error fetching scoreboard for {target_date}: {e}")
            raise StatsServiceUnavailableError("Не удалось получить табло матчей NBA")

        gh_set = safe_extract_result_set(raw_data, "GameHeader")
        ls_set = safe_extract_result_set(raw_data, "LineScore")
        ss_set = safe_extract_result_set(raw_data, "SeriesStandings")

        gh_headers = gh_set.get("headers", [])
        gh_rows = gh_set.get("rowSet", [])
        ls_headers = ls_set.get("headers", [])
        ls_rows = ls_set.get("rowSet", [])
        ss_headers = ss_set.get("headers", [])
        ss_rows = ss_set.get("rowSet", [])

        # ШАГ 1: Логирование структуры ScoreboardV2
        logger.info(f"[SCOREBOARD RAW] game_date={game_date}, target_date={target_date}, gh_rows={len(gh_rows)}, ls_rows={len(ls_rows)}")
        logger.info(f"[SCOREBOARD RAW] LineScore headers: {ls_headers}")
        for r in ls_rows:
            logger.info(f"[SCOREBOARD RAW] LineScore row: {r}")

        # Build mapping for SeriesStandings: game_id -> series_leader
        series_map: dict[str, Optional[str]] = {}
        if "GAME_ID" in ss_headers and "SERIES_LEADER" in ss_headers:
            g_idx = ss_headers.index("GAME_ID")
            l_idx = ss_headers.index("SERIES_LEADER")
            for r in ss_rows:
                series_map[str(r[g_idx])] = str(r[l_idx]) if r[l_idx] else None

        # Build mapping for LineScore: (game_id, team_id) -> row
        ls_map: dict[tuple[str, int], list[Any]] = {}
        if "GAME_ID" in ls_headers and "TEAM_ID" in ls_headers:
            g_idx = ls_headers.index("GAME_ID")
            t_idx = ls_headers.index("TEAM_ID")
            for r in ls_rows:
                ls_map[(str(r[g_idx]), int(r[t_idx]))] = r

        # ШАГ 2: БОЕВОЙ CDN LIVE ENDPOINT + ScoreboardV3 fallback
        try:
            from zoneinfo import ZoneInfo
            curr_et = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
        except Exception:
            curr_et = datetime.now(timezone(timedelta(hours=-5))).strftime("%Y-%m-%d")

        live_scores_map: dict[str, dict[str, Any]] = {}
        if target_date == curr_et:
            live_scores_map = await self._fetch_cdn_live_scoreboard()

        games: list[GameScoreEntryDTO] = []
        for row in gh_rows:
            def _gh(col: str) -> Any:
                return row[gh_headers.index(col)] if col in gh_headers else None

            game_id = str(_gh("GAME_ID"))
            raw_status_id = _gh("GAME_STATUS_ID")
            try:
                status_id = int(raw_status_id) if raw_status_id is not None else 1
            except (ValueError, TypeError):
                status_id = 1

            status_text = str(_gh("GAME_STATUS_TEXT") or "").strip()
            home_team_id = int(_gh("HOME_TEAM_ID"))
            away_team_id = int(_gh("VISITOR_TEAM_ID"))
            arena = _gh("ARENA_NAME")

            live_period_raw = _gh("LIVE_PERIOD")
            try:
                live_period = int(live_period_raw) if live_period_raw is not None else 0
            except (ValueError, TypeError):
                live_period = 0

            live_pc_time = str(_gh("LIVE_PC_TIME") or "").strip()

            home_row = ls_map.get((game_id, home_team_id))
            away_row = ls_map.get((game_id, away_team_id))

            def _ls_val(r: Any, col: str) -> Any:
                if not r:
                    return None
                if isinstance(r, dict):
                    return r.get(col)
                if isinstance(r, (list, tuple)) and col in ls_headers:
                    return r[ls_headers.index(col)]
                return None

            def _pts(val: Any) -> Optional[int]:
                if val is None or val == "" or str(val).lower() == "none":
                    return None
                try:
                    return int(val)
                except (ValueError, TypeError):
                    return None

            def _extract_team_pts(row_item: Any) -> Optional[int]:
                if not row_item:
                    return None
                pts_val = _pts(_ls_val(row_item, "PTS"))
                q_cols = [
                    "PTS_QTR1", "PTS_QTR2", "PTS_QTR3", "PTS_QTR4",
                    "PTS_OT1", "PTS_OT2", "PTS_OT3", "PTS_OT4",
                    "PTS_OT5", "PTS_OT6", "PTS_OT7", "PTS_OT8",
                    "PTS_OT9", "PTS_OT10",
                ]
                q_pts = [_ls_val(row_item, c) for c in q_cols]
                calculated_score = sum(
                    int(p) for p in q_pts
                    if p is not None and str(p).strip().lstrip('-').isdigit() and int(p) > 0
                )
                if pts_val is None or pts_val == 0:
                    if calculated_score > 0:
                        pts_val = calculated_score
                return pts_val

            def _extract_ls_periods(row_item: Any) -> tuple[list[int], list[int]]:
                if not row_item:
                    return [], []
                q_cols = ["PTS_QTR1", "PTS_QTR2", "PTS_QTR3", "PTS_QTR4"]
                ot_cols = [f"PTS_OT{i}" for i in range(1, 11)]

                regular: list[int] = []
                for c in q_cols:
                    v = _ls_val(row_item, c)
                    pts = _pts(v)
                    if pts is not None:
                        regular.append(pts)

                ot: list[int] = []
                for c in ot_cols:
                    v = _ls_val(row_item, c)
                    pts = _pts(v)
                    if pts is not None and pts > 0:
                        ot.append(pts)
                return regular, ot

            home_score = _extract_team_pts(home_row)
            if home_score is None:
                home_score = _pts(_gh("PTS_HOME"))

            away_score = _extract_team_pts(away_row)
            if away_score is None:
                away_score = _pts(_gh("PTS_AWAY"))

            h_periods, h_ot = _extract_ls_periods(home_row)
            a_periods, a_ot = _extract_ls_periods(away_row)

            # Priority CDN/V3 live scores update if games are missing non-zero scores or date is today
            live_info = live_scores_map.get(game_id)
            if not live_info and (target_date == curr_et or (home_score is None or home_score == 0) and (away_score is None or away_score == 0)):
                if not live_scores_map:
                    live_scores_map = await self._fetch_cdn_live_scoreboard()
                if not live_scores_map or game_id not in live_scores_map:
                    v3_scores = await self._fetch_scoreboard_v3_scores(target_date)
                    live_scores_map.update(v3_scores)
                live_info = live_scores_map.get(game_id)

            if live_info:
                cdn_h = live_info.get("home_score")
                cdn_a = live_info.get("away_score")
                if cdn_h is not None and cdn_a is not None and (cdn_h > 0 or cdn_a > 0 or home_score is None or (home_score == 0 and away_score == 0)):
                    home_score = cdn_h
                    away_score = cdn_a
                    if live_info.get("status_id") == 3 or "final" in str(live_info.get("status_text", "")).lower():
                        status_id = 3
                        status_text = live_info.get("status_text") or "Final"
                    elif live_info.get("status_id") == 2 or live_info.get("period", 0) > 0:
                        status_id = 2
                        if live_info.get("status_text"):
                            status_text = live_info.get("status_text")
                    if live_info.get("period"):
                        live_period = live_info["period"]

                cdn_hp = live_info.get("home_periods")
                cdn_ap = live_info.get("away_periods")
                if cdn_hp or cdn_ap:
                    h_periods = list(cdn_hp or [])
                    a_periods = list(cdn_ap or [])
                    h_ot = list(live_info.get("home_ot") or [])
                    a_ot = list(live_info.get("away_ot") or [])

            home_team_tri = str(_ls_val(home_row, "TEAM_ABBREVIATION") or "")
            if not home_team_tri or home_team_tri == "HOM":
                home_team_tri = (
                    TEAM_ID_TO_ABBR.get(home_team_id)
                    or FranchiseLineageRegistry.get_team_identity(home_team_id).abbreviation
                    or "NBA"
                )

            away_team_tri = str(_ls_val(away_row, "TEAM_ABBREVIATION") or "")
            if not away_team_tri or away_team_tri == "AWY":
                away_team_tri = (
                    TEAM_ID_TO_ABBR.get(away_team_id)
                    or FranchiseLineageRegistry.get_team_identity(away_team_id).abbreviation
                    or "NBA"
                )

            home_team_name = str(_ls_val(home_row, "TEAM_NAME") or "")
            if not home_team_name or home_team_name in ("Home Team", "Home"):
                home_team_name = (
                    FranchiseLineageRegistry.get_team_identity(home_team_id).team_name
                    or home_team_tri
                )

            away_team_name = str(_ls_val(away_row, "TEAM_NAME") or "")
            if not away_team_name or away_team_name in ("Away Team", "Away"):
                away_team_name = (
                    FranchiseLineageRegistry.get_team_identity(away_team_id).team_name
                    or away_team_tri
                )

            start_time_utc, start_time_msk = parse_game_start_time(target_date, status_text)

            st_lower = status_text.lower()
            has_points = (home_score is not None and home_score > 0) or (away_score is not None and away_score > 0)
            has_live_period = live_period >= 1
            has_clock_indicator = any(q in st_lower for q in ("q1", "q2", "q3", "q4", "ot", "halftime", "half", "end of"))

            # State Machine:
            # 1. FINAL if GAME_STATUS_ID == 3 or "final" in status_text
            if status_id == 3 or "final" in st_lower:
                status = GameStatus.FINAL
            # A scheduled tip-off alone does not prove that a delayed game has started.
            elif has_points or status_id == 2 or has_live_period or has_clock_indicator:
                status = GameStatus.LIVE
            # 3. SCHEDULED otherwise
            else:
                status = GameStatus.SCHEDULED

            if status == GameStatus.LIVE:
                home_score = home_score if home_score is not None else 0
                away_score = away_score if away_score is not None else 0

                # Fallback to BoxScore TeamStats if score is still 0:0 in Live
                if home_score == 0 and away_score == 0:
                    bs_h, bs_a = await self._fetch_box_score_team_pts(game_id, home_team_id, away_team_id)
                    if bs_h is not None and bs_h > 0:
                        home_score = bs_h
                    if bs_a is not None and bs_a > 0:
                        away_score = bs_a

                if live_info and live_info.get("game_clock"):
                    game_clock = live_info["game_clock"]
                elif any(q in st_lower for q in ("q1", "q2", "q3", "q4", "ot", "end of")):
                    game_clock = status_text
                elif "half" in st_lower or "halftime" in st_lower:
                    game_clock = "Halftime"
                elif live_period >= 1:
                    if live_pc_time:
                        game_clock = f"Q{live_period} {live_pc_time}"
                    else:
                        game_clock = f"Q{live_period}"
                elif live_pc_time:
                    game_clock = live_pc_time
                elif status_text and not any(t in st_lower for t in ("pm", "am", "et")):
                    game_clock = status_text
                else:
                    game_clock = "LIVE"
            elif status == GameStatus.FINAL:
                home_score = home_score if home_score is not None else 0
                away_score = away_score if away_score is not None else 0
                if home_score == 0 and away_score == 0:
                    bs_h, bs_a = await self._fetch_box_score_team_pts(game_id, home_team_id, away_team_id)
                    if bs_h is not None and bs_h > 0:
                        home_score = bs_h
                    if bs_a is not None and bs_a > 0:
                        away_score = bs_a
                if live_info and "ot" in str(live_info.get("game_clock", "")).lower():
                    game_clock = live_info["game_clock"]
                elif "ot" in st_lower:
                    game_clock = status_text
                else:
                    game_clock = None
            else:
                home_score = None
                away_score = None
                game_clock = None

            games.append(
                GameScoreEntryDTO(
                    game_id=game_id,
                    home_team_id=home_team_id,
                    home_team_name=home_team_name,
                    home_team_tri=home_team_tri,
                    home_score=home_score,
                    away_team_id=away_team_id,
                    away_team_name=away_team_name,
                    away_team_tri=away_team_tri,
                    away_score=away_score,
                    status=status,
                    game_clock=game_clock,
                    start_time_utc=start_time_utc,
                    start_time_msk=start_time_msk,
                    series_note=series_map.get(game_id),
                    arena=arena,
                    home_periods=h_periods,
                    away_periods=a_periods,
                    home_ot=h_ot,
                    away_ot=a_ot,
                )
            )

        logger.info(f"[SCOREBOARD RAW] game_date={game_date}, games_count={len(games)}")

        has_overnight = False
        for g in games:
            if g.start_time_msk:
                m = re.match(r"(\d{1,2}):", g.start_time_msk)
                if m and int(m.group(1)) < 12:
                    has_overnight = True
                    break
            elif g.start_time_utc:
                dt_msk = g.start_time_utc.astimezone(timezone(timedelta(hours=3)))
                if dt_msk.strftime("%Y-%m-%d") != target_date:
                    has_overnight = True
                    break

        try:
            y, m, d = target_date.split("-")
            dt_et = datetime(int(y), int(m), int(d))
            d_et = f"{d}.{m}"
            if has_overnight:
                dt_next = dt_et + timedelta(days=1)
                d_msk_next = dt_next.strftime("%d.%m")
                display_date_msk = f"{d_et} (ночь на {d_msk_next} МСК)"
            else:
                display_date_msk = f"{d_et} (МСК)"
        except Exception:
            display_date_msk = target_date

        scoreboard = ScoreboardDTO(
            date_str=target_date,
            nba_game_date=target_date,
            display_date_msk=display_date_msk,
            games=games,
            total_games=len(games),
        )

        ttl = calculate_scoreboard_ttl(scoreboard)
        await self.cache.set(cache_key, scoreboard, ttl=ttl)
        return scoreboard

    async def invalidate_scoreboard_cache(self, date_str: Optional[str] = None) -> None:
        """Evict cached scoreboard for a given date."""
        if not date_str:
            try:
                from zoneinfo import ZoneInfo
                now_et = datetime.now(ZoneInfo("America/New_York"))
            except Exception:
                now_et = datetime.now(timezone(timedelta(hours=-5)))
            target_date = now_et.strftime("%Y-%m-%d")
        else:
            target_date = date_str

        cache_key = f"stats:scoreboard:{target_date}"
        await self.cache.delete(cache_key)

    async def _fetch_cdn_live_box_score(self, game_id: str) -> Optional[GameBoxScoreDTO]:
        """Fetch real-time live box score from official NBA CDN Live JSON endpoint.

        URL: https://cdn.nba.com/static/json/liveData/boxscore/boxscore_{game_id}.json
        """
        async def _get():
            from bot.services.live_cdn import fetch_json
            return await fetch_json(f"https://cdn.nba.com/static/json/liveData/boxscore/boxscore_{game_id}.json")

        try:
            data = await self._execute_cdn(_get)
            if not data:
                return None
            game_data = data.get("game")
            if game_data and str(game_data.get("gameId")) != game_id:
                raise ValueError("CDN game identity mismatch")
            if not game_data:
                return None
            date = str(game_data.get("gameEt") or game_data.get("gameDate") or "")[:10]
            datetime.fromisoformat(date)
            if int(game_data.get("gameStatus") or 0) == 3:
                for side in ("homeTeam", "awayTeam"):
                    for player in game_data.get(side, {}).get("players", []):
                        if str(player.get("played")) == "1":
                            stats = player.get("statistics", {})
                            if not {"points", "reboundsTotal", "assists", "minutes"}.issubset(stats):
                                raise ValueError("incomplete final player inputs")
            parsed = await self._parse_cdn_or_v3_boxscore_data(game_data, game_id)
            if parsed is not None:
                from bot.services.source_observation import observe_response
                observe_response("nba_cdn_boxscore", data)
            return parsed
        except Exception as exc:
            logger.warning("[BOXSCORE CDN] game=%s parse/fetch failed: %s", game_id, type(exc).__name__)
            return None

    async def _parse_cdn_or_v3_boxscore_data(self, game_data: dict[str, Any], game_id: str) -> Optional[GameBoxScoreDTO]:
        team_names = await self._box_team_names(
            {
                int((game_data.get(side) or {}).get("teamId") or 0)
                for side in ("homeTeam", "awayTeam")
            }
        )
        return parse_modern_boxscore(game_data, game_id, team_names=team_names)

    async def _box_team_names(self, team_ids: set[int]) -> dict[int, str]:
        """Read optional local identities outside the pure response parser."""

        def read_names() -> dict[int, str]:
            return {
                team_id: FranchiseLineageRegistry.get_team_identity(team_id).team_name
                for team_id in team_ids
                if team_id > 0
            }

        return await asyncio.to_thread(read_names)

    async def _parse_v2_boxscore_data(self, raw_data: dict[str, Any], game_id: str) -> GameBoxScoreDTO:
        """Gather legacy references, then parse without network or storage access."""
        from bot.services.nba_response_parsers import parse_v2_boxscore

        teams = safe_extract_result_set(raw_data, "TeamStats")
        headers = teams.get("headers", [])
        rows = teams.get("rowSet", [])

        def field(row: list[Any], key: str) -> Any:
            return row[headers.index(key)] if key in headers else None

        needs_reference = len(rows) < 2 or any(
            not field(row, "TEAM_ID") or not field(row, "TEAM_ABBREVIATION")
            for row in rows[:2]
        )
        cached_game = None
        try:
            today = datetime.now().strftime("%Y-%m-%d")
            for day in (today, None):
                board = await self.cache.get(
                    f"stats:scoreboard:{day}" if day else "stats:scoreboard"
                )
                if board is not None:
                    cached_game = next(
                        (
                            g
                            for g in getattr(board, "games", [])
                            if g.game_id == game_id
                        ),
                        None,
                    )
                    if cached_game is not None:
                        break
        except Exception as exc:
            logger.warning("V2 scoreboard cache failed: %s", type(exc).__name__)
        found_game = cached_game if needs_reference else None
        if needs_reference and found_game is None:
            try:
                board = await self.get_scoreboard()
                found_game = next(
                    (g for g in board.games if g.game_id == game_id), None
                )
            except Exception as exc:
                logger.warning("V2 team reference unavailable: %s", type(exc).__name__)
        team_ids = {int(field(row, "TEAM_ID") or 0) for row in rows}
        players = safe_extract_result_set(raw_data, "PlayerStats")
        player_headers = players.get("headers", [])
        if "TEAM_ID" in player_headers:
            team_ids.update(
                int(row[player_headers.index("TEAM_ID")] or 0)
                for row in players.get("rowSet", [])
            )
        if found_game is not None:
            team_ids.update((found_game.home_team_id, found_game.away_team_id))
        return parse_v2_boxscore(
            raw_data,
            game_id,
            found_game=found_game,
            board_status=getattr(cached_game, "status", None),
            team_names=await self._box_team_names(team_ids),
        )

    async def _fetch_nba_web_box_score(self, game_id: str) -> GameBoxScoreDTO:
        """Use the official game page under its own request gate and the shared job budget."""
        from bot.services.nba_web_boxscore import NBAWebBoxScoreClient
        if not hasattr(self, "_web_box_client"):
            self._web_box_client = NBAWebBoxScoreClient()
        async with self._web_gate.acquire(self._min_request_interval):
            raw = await self._web_box_client.fetch(game_id, proxy=self._proxy)
        value = await self._parse_cdn_or_v3_boxscore_data(raw, game_id)
        if value is None:
            raise StatsServiceUnavailableError("NBA game page has no usable box score")
        return value.model_copy(update={"game_clock": self._format_cdn_game_clock(
            str(raw.get("gameClock") or ""), int(raw.get("period") or 0),
            str(raw.get("gameStatusText") or ""), int(raw["gameStatus"]))})

    async def _fetch_traditional_box_score(self, game_id: str) -> GameBoxScoreDTO:
        """Fetch traditional box score via BoxScoreTraditionalV3 or BoxScoreTraditionalV2."""
        # 1. Attempt BoxScoreTraditionalV3 (modern 2025-26 format with player stats)
        raw_v3 = None
        try:
            from bot.services.raw_boxscore import RawBoxScoreClient
            client = RawBoxScoreClient()

            def _fetch_v3():
                if self.live_source_mode == "stats_only":
                    from bot.services.stats_live import StatsLiveClient
                    return StatsLiveClient().fetch("boxscoretraditionalv3",
                        {"GameID": game_id, "StartPeriod": 0, "EndPeriod": 0,
                         "StartRange": 0, "EndRange": 0, "RangeType": 0},
                        proxy=self._proxy, headers=NBA_HEADERS)
                return client.fetch(game_id, proxy=self._proxy, headers=NBA_HEADERS)

            raw_v3 = await self._execute_with_resilience(_fetch_v3)
            box_v3 = client.game(raw_v3, game_id)
            if box_v3 and (box_v3.get("homeTeam", {}).get("players") or box_v3.get("awayTeam", {}).get("players")):
                res_dto = await self._parse_cdn_or_v3_boxscore_data(box_v3, game_id)
                if res_dto and (len(res_dto.home_team.all_players) > 0 or len(res_dto.away_team.all_players) > 0):
                    return res_dto
        except Exception as exc:
            from bot.services.source_policy import SourceBackpressure
            if isinstance(exc, SourceBackpressure):
                raise
            import traceback
            frames = traceback.extract_tb(exc.__traceback__)
            safe_trace = " > ".join(f"{frame.name}:{frame.lineno}" for frame in frames)
            import hashlib
            import json
            digest = hashlib.sha256(json.dumps(raw_v3, sort_keys=True, default=str).encode()).hexdigest() if raw_v3 is not None else "unavailable"
            logger.warning("[BOXSCORE V3] game=%s endpoint=boxscoretraditionalv3 error=%s sha256=%s frames=%s",
                           game_id, type(exc).__name__, digest, safe_trace)

        # 2. Legacy BoxScoreTraditionalV2 (archive games and fallback)
        def _fetch_v2():
            return boxscoretraditionalv2.BoxScoreTraditionalV2(
                proxy=self._proxy,
                game_id=game_id,
                headers=NBA_HEADERS,
                timeout=10,
            ).get_dict()

        try:
            raw_data = await self._execute_with_resilience(_fetch_v2)
        except Exception as e:
            from bot.services.source_policy import SourceBackpressure
            if isinstance(e, SourceBackpressure):
                raise
            logger.warning("[BOXSCORE V2] game=%s error=%s", game_id, type(e).__name__)
            raise StatsServiceUnavailableError("Не удалось получить протокол матча NBA")

        return await self._parse_v2_boxscore_data(raw_data, game_id)

    async def get_game_box_score(
        self, game_id: str, *, snapshot_id: int | None = None
    ) -> GameBoxScoreDTO:
        """Fetch detailed traditional box score for a specific game with adaptive TTL caching.

        All phases use the official NBA.com game page. Source failures preserve
        an explicitly stale prior observation without changing its timestamp.
        """
        cache_key = f"stats:game:{game_id}:boxscore"
        stale = await self.cache.get(cache_key, allow_stale=True)
        cached = await self.cache.get(cache_key)
        if cached:
            value = (
                cached
                if isinstance(cached, GameBoxScoreDTO)
                else GameBoxScoreDTO.model_validate(cached)
            )
            # An already saved phase transition invalidates an earlier scheduled
            # protocol. This source-cache policy never belongs in a UI handler.
            board = (
                await self.cache.get(f"stats:scoreboard:{value.game_date}")
                if value.status == "scheduled" and value.game_date
                else None
            )
            started = board is not None and any(
                game.game_id == game_id
                and game.status in (GameStatus.LIVE, GameStatus.FINAL)
                for game in board.games
            )
            if not started:
                return value
            await self.cache.delete(cache_key)

        try:
            game_box = await self._fetch_nba_web_box_score(game_id)
        except Exception:
            if stale is not None:
                old = (
                    stale
                    if isinstance(stale, GameBoxScoreDTO)
                    else GameBoxScoreDTO.model_validate(stale)
                )
                if old.status in ("live", "final") and old.fetched_at is not None:
                    return old.model_copy(update={"is_stale": True})
            raise

        game_box = game_box.model_copy(
            update={"fetched_at": datetime.now(timezone.utc), "is_stale": False}
        )
        ttl = (
            10
            if not (game_box.home_team.all_players or game_box.away_team.all_players)
            else calculate_boxscore_ttl(game_box)
        )
        await self.cache.set(cache_key, game_box, ttl=ttl)
        return game_box
