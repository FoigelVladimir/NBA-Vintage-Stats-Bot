"""NBA match and scoreboard retrieval used by the shared NBA adapter."""

import asyncio
import logging
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from nba_api.stats.endpoints import boxscoretraditionalv2, scoreboardv2, scoreboardv3

from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry
from bot.schemas.scoreboard import GameBoxScoreDTO, GameScoreEntryDTO, GameStatus, ScoreboardDTO
from bot.schemas.team_ids import TEAM_ID_TO_ABBR
from bot.services.base_stats_provider import StatsServiceUnavailableError
from bot.services.cache_service import calculate_boxscore_ttl, calculate_scoreboard_ttl
from bot.live.response_parsers import _parse_cdn_periods, format_game_clock, parse_modern_boxscore
from bot.services.nba_response_parsers import safe_extract_result_set
from bot.services.nba_stats_transport import NBA_HEADERS

logger = logging.getLogger(__name__)


def parse_game_start_time(date_str: str, status_text: str) -> tuple[Optional[datetime], Optional[str]]:
    """Compatibility facade for confirmed Eastern start conversion."""
    from bot.domain.game_time import MOSCOW, parse_eastern_start

    start = parse_eastern_start(date_str, status_text)
    return (start, start.astimezone(MOSCOW).strftime("%H:%M МСК")) if start is not None else (None, None)



class LiveNBASource:
    """Match retrieval using the cache, proxy and request gate of NBAApiAdapter."""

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
            from bot.live.cdn_client import fetch_json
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
        from bot.live.stats_scoreboard import StatsLiveClient, parse_stats_board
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
            from bot.live.cdn_client import fetch_json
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
        from bot.live.response_parsers import parse_v2_boxscore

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
        from bot.live.web_boxscore import NBAWebBoxScoreClient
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
            from bot.live.boxscore_contract import RawBoxScoreClient
            client = RawBoxScoreClient()

            def _fetch_v3():
                if self.live_source_mode == "stats_only":
                    from bot.live.stats_scoreboard import StatsLiveClient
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
