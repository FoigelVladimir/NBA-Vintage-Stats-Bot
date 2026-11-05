"""Pure Live scoreboard and box score parsing."""

import re
from collections.abc import Mapping
from typing import Any, Optional

from bot.domain.errors import StatsServiceUnavailableError
from bot.schemas.scoreboard import (
    BoxScorePlayerItemDTO,
    GameBoxScoreDTO,
    GameScoreEntryDTO,
    GameStatus,
    TeamBoxScoreDTO,
)
from bot.schemas.team_ids import TEAM_ID_TO_ABBR
from bot.services.nba_response_parsers import (
    _optional_float,
    format_iso_minutes,
    safe_extract_result_set,
)


def _parse_cdn_periods(periods_raw: list[Any]) -> tuple[list[int], list[int]]:
    """Parse period scores from CDN / V3 periods list into (regular_quarters, overtimes)."""
    regular: list[int] = []
    ot: list[int] = []
    if not isinstance(periods_raw, list):
        return regular, ot
    for p in periods_raw:
        score_val: Optional[int] = None
        p_type = ""
        p_num = 0
        if isinstance(p, dict):
            raw_s = p.get("score")
            p_type = str(p.get("periodType") or "").upper()
            try:
                p_num = int(p.get("period") or 0)
            except (ValueError, TypeError):
                p_num = 0
            if raw_s is not None and str(raw_s).strip() != "":
                try:
                    score_val = int(raw_s)
                except (ValueError, TypeError):
                    score_val = None
        elif isinstance(p, (int, float)):
            score_val = int(p)

        if score_val is not None:
            if (
                p_type == "OVERTIME"
                or (p_num > 4 and p_type != "REGULAR")
                or len(regular) >= 4
            ):
                ot.append(score_val)
            else:
                regular.append(score_val)
    return regular, ot


def format_game_clock(
    raw_clock: Optional[str],
    period: int,
    status_text: str,
    status_id: int = 1,
) -> Optional[str]:
    """Format live game clock from CDN / V3 period and duration string."""
    st = (status_text or "").strip()
    st_lower = st.lower()
    if status_id == 3 or "final" in st_lower:
        return "Final"
    if "half" in st_lower or "halftime" in st_lower:
        return "Halftime"
    if any(q in st_lower for q in ("q1", "q2", "q3", "q4", "ot", "end of")):
        return st

    clock_str = ""
    if raw_clock:
        m = re.match(r"PT(?:(\d+)M)?(?:([\d\.]+)S)?", raw_clock)
        if m:
            mins = int(m.group(1) or 0)
            secs = int(float(m.group(2) or 0))
            clock_str = f"{mins:02d}:{secs:02d}"

    if period and period >= 1:
        prefix = (
            f"Q{period}" if period <= 4 else (f"OT{period - 4}" if period > 5 else "OT")
        )
        if clock_str:
            return f"{prefix} {clock_str}"
        return prefix

    return clock_str or (
        st if st and not any(t in st_lower for t in ("pm", "am", "et")) else "LIVE"
    )


def parse_modern_boxscore(
    game_data: dict[str, Any],
    game_id: str,
    *,
    team_names: Mapping[int, str] | None = None,
) -> Optional[GameBoxScoreDTO]:
    """Parse modern CDN or BoxScoreTraditionalV3 box score JSON object into GameBoxScoreDTO."""
    if not game_data:
        return None

    home_team_raw = game_data.get("homeTeam") or {}
    away_team_raw = game_data.get("awayTeam") or {}

    home_id = int(home_team_raw.get("teamId") or 0)
    away_id = int(away_team_raw.get("teamId") or 0)

    home_tri = str(
        home_team_raw.get("teamTricode") or home_team_raw.get("teamAbbreviation") or ""
    )
    away_tri = str(
        away_team_raw.get("teamTricode") or away_team_raw.get("teamAbbreviation") or ""
    )

    if not home_tri or home_tri == "HOM":
        home_tri = TEAM_ID_TO_ABBR.get(home_id) or "—" or "NBA"
    if not away_tri or away_tri == "AWY":
        away_tri = TEAM_ID_TO_ABBR.get(away_id) or "—" or "NBA"

    home_name = str(
        home_team_raw.get("teamName") or home_team_raw.get("teamCity") or ""
    )
    away_name = str(
        away_team_raw.get("teamName") or away_team_raw.get("teamCity") or ""
    )

    if not home_name or home_name in ("Home Team", "Home"):
        home_name = (team_names or {}).get(home_id, "Нет данных") or home_tri
    if not away_name or away_name in ("Away Team", "Away"):
        away_name = (team_names or {}).get(away_id, "Нет данных") or away_tri

    def _parse_team_players(
        raw_players: list[dict[str, Any]],
    ) -> list[BoxScorePlayerItemDTO]:
        parsed_players: list[BoxScorePlayerItemDTO] = []
        for idx, p in enumerate(raw_players):
            person_id = int(p.get("personId") or p.get("player_id") or 0)
            name = str(p.get("name") or p.get("playerName") or "").strip()
            if not name:
                first = str(p.get("firstName") or "").strip()
                fam = str(p.get("familyName") or "").strip()
                if first or fam:
                    name = f"{first} {fam}".strip()
                else:
                    name = str(p.get("nameI") or "Player")

            jersey = str(p.get("jerseyNum") or p.get("jerseyNumber") or "")
            pos = str(p.get("position") or "").strip()

            status_field = str(p.get("status") or "").upper()
            played_field = str(p.get("played")) if p.get("played") is not None else None
            not_playing_reason = str(
                p.get("notPlayingReason") or p.get("comment") or ""
            ).strip()

            candidate_stats = p.get("statistics")
            stats: dict[str, Any] = (
                candidate_stats if isinstance(candidate_stats, dict) else {}
            )
            min_raw = p.get("minutes") or stats.get("minutes")

            is_dnp = (
                played_field == "0"
                or bool(not_playing_reason)
                or status_field == "INACTIVE"
                or str(min_raw).strip().upper() == "DNP"
            )

            if is_dnp:
                minutes = "DNP"
                pts = 0
                reb = 0
                ast = 0
                stl = 0
                blk = 0
                fg_pct = None
                plus_minus = None
            else:
                if min_raw and str(min_raw).strip() not in (
                    "",
                    "0",
                    "0:00",
                    "PT00M00.00S",
                    "PT0M00S",
                ):
                    minutes = format_iso_minutes(min_raw)
                    is_dnp = False
                elif (
                    stats.get("points") is not None
                    and int(stats.get("points") or 0) > 0
                ):
                    minutes = format_iso_minutes(min_raw) if min_raw else "0:00"
                    is_dnp = False
                elif played_field == "1":
                    minutes = format_iso_minutes(min_raw) if min_raw else "0:00"
                    is_dnp = False
                elif not min_raw and not not_playing_reason and not stats:
                    is_dnp = True
                    minutes = "DNP"
                else:
                    if not min_raw or str(min_raw).strip() in ("", "0", "0:00"):
                        is_dnp = True
                        minutes = "DNP"
                    else:
                        minutes = format_iso_minutes(min_raw)
                        is_dnp = False

                if is_dnp:
                    pts = 0
                    reb = 0
                    ast = 0
                    stl = 0
                    blk = 0
                    fg_pct = None
                    plus_minus = None
                else:
                    pts = int(
                        (
                            stats.get("points")
                            if stats.get("points") is not None
                            else (p.get("pts") or 0)
                        )
                        or 0
                    )
                    reb = int(
                        (
                            stats.get("reboundsTotal")
                            if stats.get("reboundsTotal") is not None
                            else (stats.get("reb") or p.get("reb") or 0)
                        )
                        or 0
                    )
                    ast = int(
                        (
                            stats.get("assists")
                            if stats.get("assists") is not None
                            else (stats.get("ast") or p.get("ast") or 0)
                        )
                        or 0
                    )
                    stl = int(
                        (
                            stats.get("steals")
                            if stats.get("steals") is not None
                            else (stats.get("stl") or p.get("stl") or 0)
                        )
                        or 0
                    )
                    blk = int(
                        (
                            stats.get("blocks")
                            if stats.get("blocks") is not None
                            else (stats.get("blk") or p.get("blk") or 0)
                        )
                        or 0
                    )

                    fg_pct_raw = (
                        stats.get("fieldGoalsPercentage")
                        if stats.get("fieldGoalsPercentage") is not None
                        else stats.get("fg_pct")
                    )
                    try:
                        fg_pct = float(fg_pct_raw) if fg_pct_raw is not None else None
                    except (ValueError, TypeError):
                        fg_pct = None

                    pm_raw = (
                        stats.get("plusMinusPoints")
                        if stats.get("plusMinusPoints") is not None
                        else stats.get("plus_minus")
                    )
                    try:
                        plus_minus = int(float(pm_raw)) if pm_raw is not None else None
                    except (ValueError, TypeError):
                        plus_minus = None

            starter_field = p.get("starter")
            if starter_field is not None:
                is_starter = str(starter_field) in ("1", "true", "True")
            elif pos in ("F", "C", "G") and idx < 5:
                is_starter = True
            elif idx < 5 and not is_dnp:
                is_starter = True
            else:
                is_starter = False

            parsed_players.append(
                BoxScorePlayerItemDTO(
                    player_id=person_id,
                    player_name=name,
                    jersey_number=jersey,
                    position=pos,
                    minutes=minutes,
                    pts=pts,
                    reb=reb,
                    ast=ast,
                    stl=stl,
                    blk=blk,
                    fg_pct=fg_pct,
                    fgm=stats.get("fieldGoalsMade"),
                    fga=stats.get("fieldGoalsAttempted"),
                    fg3m=stats.get("threePointersMade"),
                    fg3a=stats.get("threePointersAttempted"),
                    ftm=stats.get("freeThrowsMade"),
                    fta=stats.get("freeThrowsAttempted"),
                    tov=stats.get("turnovers"),
                    oreb=stats.get("reboundsOffensive"),
                    dreb=stats.get("reboundsDefensive"),
                    pf=stats.get("foulsPersonal"),
                    plus_minus=plus_minus,
                    is_starter=is_starter,
                    is_dnp=is_dnp,
                )
            )
        return parsed_players

    home_players = _parse_team_players(home_team_raw.get("players") or [])
    away_players = _parse_team_players(away_team_raw.get("players") or [])

    # A roster is not evidence that its players appeared in this game.

    # Starters and Bench split with deterministic sorting (Block 2)
    def _split_and_sort(
        players: list[BoxScorePlayerItemDTO],
    ) -> tuple[
        list[BoxScorePlayerItemDTO],
        list[BoxScorePlayerItemDTO],
        list[BoxScorePlayerItemDTO],
    ]:
        starters = [p for p in players if p.is_starter]
        if len(starters) == 0 and len(players) >= 5:
            starters = [p.model_copy(update={"is_starter": True}) for p in players[:5]]
            bench_rest = players[5:]
        else:
            bench_rest = [p for p in players if not p.is_starter]

        rotation = [p for p in bench_rest if not p.is_dnp]
        dnp = [p for p in bench_rest if p.is_dnp]

        from bot.schemas.scoreboard import _parse_boxscore_minutes_to_seconds

        def _sort_key(p: BoxScorePlayerItemDTO) -> tuple[int, int, str]:
            return (
                -_parse_boxscore_minutes_to_seconds(p.minutes),
                -p.pts,
                p.player_name,
            )

        rotation.sort(key=_sort_key)
        sorted_bench = rotation + dnp
        return starters, sorted_bench, starters + sorted_bench

    h_starters, h_bench, h_all = _split_and_sort(home_players)
    a_starters, a_bench, a_all = _split_and_sort(away_players)

    h_score_raw = (
        home_team_raw.get("score")
        if home_team_raw.get("score") is not None
        else (home_team_raw.get("statistics") or {}).get("points")
    )
    a_score_raw = (
        away_team_raw.get("score")
        if away_team_raw.get("score") is not None
        else (away_team_raw.get("statistics") or {}).get("points")
    )

    h_score = (
        int(h_score_raw or 0) if h_score_raw is not None else sum(p.pts for p in h_all)
    )
    a_score = (
        int(a_score_raw or 0) if a_score_raw is not None else sum(p.pts for p in a_all)
    )
    if h_score == 0 and any(p.pts > 0 for p in h_all):
        h_score = sum(p.pts for p in h_all)
    if a_score == 0 and any(p.pts > 0 for p in a_all):
        a_score = sum(p.pts for p in a_all)

    h_periods, h_ot = _parse_cdn_periods(home_team_raw.get("periods") or [])
    a_periods, a_ot = _parse_cdn_periods(away_team_raw.get("periods") or [])

    home_box = TeamBoxScoreDTO(
        game_id=game_id,
        team_id=home_id,
        team_name=home_name,
        team_tri=home_tri,
        is_home=True,
        total_score=h_score,
        starters=h_starters,
        bench=h_bench,
        all_players=h_all,
        periods=h_periods,
        ot=h_ot,
    )

    away_box = TeamBoxScoreDTO(
        game_id=game_id,
        team_id=away_id,
        team_name=away_name,
        team_tri=away_tri,
        is_home=False,
        total_score=a_score,
        starters=a_starters,
        bench=a_bench,
        all_players=a_all,
        periods=a_periods,
        ot=a_ot,
    )

    game_status_val = int(game_data.get("gameStatus") or 0)
    status_text = str(game_data.get("gameStatusText") or "").strip().lower()

    if game_status_val == 3 or "final" in status_text:
        status = "final"
    elif game_status_val == 2 or any(
        q in status_text for q in ("q1", "q2", "q3", "q4", "ot", "half")
    ):
        status = "live"
    elif game_status_val == 1:
        status = "scheduled"
    elif (h_score + a_score) > 0 or any(p.pts > 0 for p in h_all + a_all):
        status = "live"
    else:
        status = "scheduled"

    game_date = str(game_data.get("gameEt") or game_data.get("gameDate") or "")[:10]
    if not game_date:
        game_date = (
            ""  # Traditional endpoints require an accepted scoreboard reference.
        )

    return GameBoxScoreDTO(
        game_id=game_id,
        game_date=game_date,
        status=status,
        home_team=home_box,
        away_team=away_box,
    )


def parse_v2_boxscore(
    raw_data: dict[str, Any],
    game_id: str,
    *,
    found_game: GameScoreEntryDTO | None = None,
    board_status: GameStatus | None = None,
    team_names: Mapping[int, str] | None = None,
) -> GameBoxScoreDTO:
    """Parse legacy BoxScoreTraditionalV2 response data into GameBoxScoreDTO."""
    ps_set = safe_extract_result_set(raw_data, "PlayerStats")
    ts_set = safe_extract_result_set(raw_data, "TeamStats")

    ps_headers = ps_set.get("headers", [])
    ps_rows = ps_set.get("rowSet", [])
    ts_headers = ts_set.get("headers", [])
    ts_rows = ts_set.get("rowSet", [])

    def _get_val(row: list[Any], headers: list[str], col: str) -> Any:
        if col in headers:
            return row[headers.index(col)]
        return None

    away_team_dict: dict[str, Any] = {}
    home_team_dict: dict[str, Any] = {}

    if len(ts_rows) >= 2:
        away_row = ts_rows[0]
        home_row = ts_rows[1]
        away_team_dict = {
            "team_id": int(_get_val(away_row, ts_headers, "TEAM_ID") or 0),
            "team_name": str(
                _get_val(away_row, ts_headers, "TEAM_NAME")
                or _get_val(away_row, ts_headers, "TEAM_CITY")
                or ""
            ),
            "team_tri": str(_get_val(away_row, ts_headers, "TEAM_ABBREVIATION") or ""),
            "pts": int(_get_val(away_row, ts_headers, "PTS") or 0),
        }
        home_team_dict = {
            "team_id": int(_get_val(home_row, ts_headers, "TEAM_ID") or 0),
            "team_name": str(
                _get_val(home_row, ts_headers, "TEAM_NAME")
                or _get_val(home_row, ts_headers, "TEAM_CITY")
                or ""
            ),
            "team_tri": str(_get_val(home_row, ts_headers, "TEAM_ABBREVIATION") or ""),
            "pts": int(_get_val(home_row, ts_headers, "PTS") or 0),
        }
    elif len(ts_rows) == 1:
        r0 = ts_rows[0]
        home_team_dict = {
            "team_id": int(_get_val(r0, ts_headers, "TEAM_ID") or 0),
            "team_name": str(_get_val(r0, ts_headers, "TEAM_NAME") or ""),
            "team_tri": str(_get_val(r0, ts_headers, "TEAM_ABBREVIATION") or ""),
            "pts": int(_get_val(r0, ts_headers, "PTS") or 0),
        }

    if found_game:
        if not home_team_dict.get("team_id"):
            home_team_dict["team_id"] = getattr(found_game, "home_team_id", 0)
        if not away_team_dict.get("team_id"):
            away_team_dict["team_id"] = getattr(found_game, "away_team_id", 0)
        if (
            not home_team_dict.get("team_tri")
            or home_team_dict.get("team_tri") == "HOM"
        ):
            home_team_dict["team_tri"] = (
                getattr(found_game, "home_team_tri", None) or ""
            )
        if (
            not away_team_dict.get("team_tri")
            or away_team_dict.get("team_tri") == "AWY"
        ):
            away_team_dict["team_tri"] = (
                getattr(found_game, "away_team_tri", None) or ""
            )
        if not home_team_dict.get("team_name") or home_team_dict.get("team_name") in (
            "Home Team",
            "Home",
        ):
            home_team_dict["team_name"] = (
                getattr(found_game, "home_team_name", None) or ""
            )
        if not away_team_dict.get("team_name") or away_team_dict.get("team_name") in (
            "Away Team",
            "Away",
        ):
            away_team_dict["team_name"] = (
                getattr(found_game, "away_team_name", None) or ""
            )
        if not home_team_dict.get("pts") and getattr(found_game, "home_score", None):
            home_team_dict["pts"] = int(found_game.home_score or 0)
        if not away_team_dict.get("pts") and getattr(found_game, "away_score", None):
            away_team_dict["pts"] = int(found_game.away_score or 0)

    if not home_team_dict.get("team_id") or not away_team_dict.get("team_id"):
        ps_team_ids = []
        for r in ps_rows:
            tid = int(_get_val(r, ps_headers, "TEAM_ID") or 0)
            if tid and tid not in ps_team_ids:
                ps_team_ids.append(tid)
        if len(ps_team_ids) >= 2:
            if not away_team_dict.get("team_id"):
                away_team_dict["team_id"] = ps_team_ids[0]
            if not home_team_dict.get("team_id"):
                home_team_dict["team_id"] = ps_team_ids[1]

    h_id = home_team_dict.get("team_id", 0)
    a_id = away_team_dict.get("team_id", 0)

    h_tri = home_team_dict.get("team_tri") or ""
    if not h_tri or h_tri == "HOM":
        h_tri = TEAM_ID_TO_ABBR.get(h_id) or TEAM_ID_TO_ABBR.get(h_id, "—") or "NBA"
    home_team_dict["team_tri"] = h_tri

    a_tri = away_team_dict.get("team_tri") or ""
    if not a_tri or a_tri == "AWY":
        a_tri = TEAM_ID_TO_ABBR.get(a_id) or TEAM_ID_TO_ABBR.get(a_id, "—") or "NBA"
    away_team_dict["team_tri"] = a_tri

    h_name = home_team_dict.get("team_name") or ""
    if not h_name or h_name in ("Home Team", "Home"):
        h_name = (team_names or {}).get(h_id, "Нет данных") or h_tri
    home_team_dict["team_name"] = h_name

    a_name = away_team_dict.get("team_name") or ""
    if not a_name or a_name in ("Away Team", "Away"):
        a_name = (team_names or {}).get(a_id, "Нет данных") or a_tri
    away_team_dict["team_name"] = a_name

    home_players: list[BoxScorePlayerItemDTO] = []
    away_players: list[BoxScorePlayerItemDTO] = []

    for p_row in ps_rows:
        p_team_id = int(_get_val(p_row, ps_headers, "TEAM_ID") or 0)
        player_id = int(_get_val(p_row, ps_headers, "PLAYER_ID") or 0)
        player_name = str(_get_val(p_row, ps_headers, "PLAYER_NAME") or "Player")
        start_pos = str(_get_val(p_row, ps_headers, "START_POSITION") or "").strip()
        comment = str(_get_val(p_row, ps_headers, "COMMENT") or "").strip()
        min_raw = _get_val(p_row, ps_headers, "MIN")

        is_dnp = (
            bool(comment)
            or min_raw is None
            or str(min_raw).strip() == ""
            or str(min_raw).strip().upper() == "DNP"
        )
        if is_dnp:
            minutes = "DNP"
        else:
            minutes = format_iso_minutes(min_raw)

        def _to_int(val: Any) -> int:
            if val is None or val == "":
                return 0
            try:
                return int(val)
            except (ValueError, TypeError):
                return 0

        def _to_opt_float(val: Any) -> Optional[float]:
            if val is None or val == "":
                return None
            try:
                return float(val)
            except (ValueError, TypeError):
                return None

        def _to_opt_int(val: Any) -> Optional[int]:
            if val is None or val == "":
                return None
            try:
                return int(val)
            except (ValueError, TypeError):
                return None

        pts = _to_int(_get_val(p_row, ps_headers, "PTS")) if not is_dnp else 0
        reb = _to_int(_get_val(p_row, ps_headers, "REB")) if not is_dnp else 0
        ast = _to_int(_get_val(p_row, ps_headers, "AST")) if not is_dnp else 0
        stl = _to_int(_get_val(p_row, ps_headers, "STL")) if not is_dnp else 0
        blk = _to_int(_get_val(p_row, ps_headers, "BLK")) if not is_dnp else 0
        fg_pct = (
            _to_opt_float(_get_val(p_row, ps_headers, "FG_PCT")) if not is_dnp else None
        )
        plus_minus = (
            _to_opt_int(_get_val(p_row, ps_headers, "PLUS_MINUS"))
            if not is_dnp
            else None
        )

        is_starter = start_pos in ("F", "C", "G") if start_pos else False

        p_dto = BoxScorePlayerItemDTO(
            player_id=player_id,
            player_name=player_name,
            position=start_pos,
            minutes=minutes,
            pts=pts,
            reb=reb,
            ast=ast,
            stl=stl,
            blk=blk,
            fg_pct=fg_pct,
            fgm=_to_opt_int(_get_val(p_row, ps_headers, "FGM")),
            fga=_to_opt_int(_get_val(p_row, ps_headers, "FGA")),
            fg3m=_to_opt_int(_get_val(p_row, ps_headers, "FG3M")),
            fg3a=_to_opt_int(_get_val(p_row, ps_headers, "FG3A")),
            ftm=_to_opt_int(_get_val(p_row, ps_headers, "FTM")),
            fta=_to_opt_int(_get_val(p_row, ps_headers, "FTA")),
            tov=_to_opt_int(_get_val(p_row, ps_headers, "TO")),
            oreb=_to_opt_int(_get_val(p_row, ps_headers, "OREB")),
            dreb=_to_opt_int(_get_val(p_row, ps_headers, "DREB")),
            pf=_to_opt_int(_get_val(p_row, ps_headers, "PF")),
            plus_minus=plus_minus,
            is_starter=is_starter,
            is_dnp=is_dnp,
        )

        if p_team_id == home_team_dict.get("team_id"):
            home_players.append(p_dto)
        else:
            away_players.append(p_dto)

    # Empty PlayerStats remains unknown; roster membership cannot establish DNP.

    def _split_and_sort_v2(
        players: list[BoxScorePlayerItemDTO],
    ) -> tuple[
        list[BoxScorePlayerItemDTO],
        list[BoxScorePlayerItemDTO],
        list[BoxScorePlayerItemDTO],
    ]:
        starters = [p for p in players if p.is_starter]
        if len(starters) == 0 and len(players) >= 5:
            starters = [p.model_copy(update={"is_starter": True}) for p in players[:5]]
            bench_rest = players[5:]
        else:
            bench_rest = [p for p in players if not p.is_starter]

        rotation = [p for p in bench_rest if not p.is_dnp]
        dnp = [p for p in bench_rest if p.is_dnp]

        from bot.schemas.scoreboard import _parse_boxscore_minutes_to_seconds

        def _sort_key(p: BoxScorePlayerItemDTO) -> tuple[int, int, str]:
            return (
                -_parse_boxscore_minutes_to_seconds(p.minutes),
                -p.pts,
                p.player_name,
            )

        rotation.sort(key=_sort_key)
        sorted_bench = rotation + dnp
        return starters, sorted_bench, starters + sorted_bench

    home_starters, home_bench, home_all = _split_and_sort_v2(home_players)
    away_starters, away_bench, away_all = _split_and_sort_v2(away_players)

    home_total_pts = home_team_dict.get("pts") or sum(p.pts for p in home_all)
    away_total_pts = away_team_dict.get("pts") or sum(p.pts for p in away_all)

    v2_h_periods = getattr(found_game, "home_periods", []) if found_game else []
    v2_a_periods = getattr(found_game, "away_periods", []) if found_game else []
    v2_h_ot = getattr(found_game, "home_ot", []) if found_game else []
    v2_a_ot = getattr(found_game, "away_ot", []) if found_game else []

    h_tname = home_team_dict.get("team_name")
    if not h_tname or h_tname in ("Home Team", "Home"):
        h_tname = (team_names or {}).get(
            home_team_dict.get("team_id", 0), "Нет данных"
        ) or home_team_dict.get("team_tri", "NBA")

    a_tname = away_team_dict.get("team_name")
    if not a_tname or a_tname in ("Away Team", "Away"):
        a_tname = (team_names or {}).get(
            away_team_dict.get("team_id", 0), "Нет данных"
        ) or away_team_dict.get("team_tri", "NBA")

    home_box = TeamBoxScoreDTO(
        game_id=game_id,
        team_id=home_team_dict.get("team_id", 0),
        team_name=h_tname,
        team_tri=home_team_dict.get("team_tri", "NBA"),
        is_home=True,
        total_score=home_total_pts,
        starters=home_starters,
        bench=home_bench,
        all_players=home_all,
        periods=list(v2_h_periods or []),
        ot=list(v2_h_ot or []),
    )

    away_box = TeamBoxScoreDTO(
        game_id=game_id,
        team_id=away_team_dict.get("team_id", 0),
        team_name=a_tname,
        team_tri=away_team_dict.get("team_tri", "NBA"),
        is_home=False,
        total_score=away_total_pts,
        starters=away_starters,
        bench=away_bench,
        all_players=away_all,
        periods=list(v2_a_periods or []),
        ot=list(v2_a_ot or []),
    )

    total_pts = home_box.total_score + away_box.total_score
    has_minutes = any(
        getattr(p, "minutes", "") not in ("0:00", "0", "DNP", "")
        for p in home_box.all_players + away_box.all_players
    )
    has_pts = any(
        getattr(p, "pts", 0) > 0 for p in home_box.all_players + away_box.all_players
    )

    sb_game_status = board_status

    if sb_game_status == GameStatus.FINAL:
        status = "final"
    elif sb_game_status == GameStatus.LIVE:
        status = "live"
    elif total_pts > 0 or has_pts or has_minutes:
        status = "live"
    elif sb_game_status == GameStatus.SCHEDULED:
        status = "scheduled"
    else:
        status = "scheduled"

    game_date = ""  # Traditional endpoints do not attest the game date.

    return GameBoxScoreDTO(
        game_id=game_id,
        game_date=game_date,
        status=status,
        home_team=home_box,
        away_team=away_box,
    )
