"""Fetch one short league-wide player game window without per-player fan-out."""
from datetime import date, datetime
import math

from nba_api.stats.endpoints import playergamelogs

from bot.schemas.player_game_batch import GAME_STAT_FIELDS, PlayerGameBatch, PlayerGameRow
from bot.schemas.stats import GameLogEntryDTO

BADGES = {"Regular Season": "🏀 РЕГ", "Playoffs": "🏆 ПО", "Pre Season": "⚡ PRE"}


def _number(value, *, integer=False):
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValueError("boolean statistical value")
    parsed = float(value)
    if not math.isfinite(parsed) or parsed < 0 or (integer and not parsed.is_integer()):
        raise ValueError("invalid statistical value")
    return int(parsed) if integer else parsed


def _game_date(value):
    text = str(value or "")
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).date().isoformat()
    except ValueError:
        for format_ in ("%b %d, %Y", "%m/%d/%Y"):
            try:
                return datetime.strptime(text, format_).date().isoformat()
            except ValueError:
                continue
    raise ValueError("invalid source game date")


def _seconds(value):
    if isinstance(value, str) and ":" in value:
        parts = value.split(":")
        if len(parts) != 2:
            raise ValueError("invalid minutes format")
        minutes, seconds = (_number(part) for part in parts)
        if minutes is None or seconds is None or seconds >= 60 or not minutes.is_integer():
            raise ValueError("invalid minutes format")
        return minutes * 60 + seconds
    minutes = _number(value)
    if minutes is None:
        raise ValueError("missing played minutes")
    return minutes * 60


async def fetch_player_game_batch(transport, season, competition, date_from, date_to):
    """Return validated rows; endpoint/JSON errors propagate instead of becoming []."""
    window = PlayerGameBatch(season=season, competition=competition,
                             date_from=date_from, date_to=date_to)

    def fetch():
        return playergamelogs.PlayerGameLogs(
            season_nullable=season, season_type_nullable=competition,
            date_from_nullable=window.date_from.strftime("%m/%d/%Y"),
            date_to_nullable=window.date_to.strftime("%m/%d/%Y"),
            player_id_nullable="", league_id_nullable="00", per_mode_simple_nullable="Totals",
            proxy=transport._proxy, timeout=10,
        ).get_dict()

    raw = await transport._execute_with_resilience(fetch)
    tables = raw.get("resultSets") if isinstance(raw, dict) else None
    matches = [table for table in tables or []
               if isinstance(table, dict) and table.get("name") == "PlayerGameLogs"]
    if len(matches) != 1:
        raise ValueError("missing or ambiguous PlayerGameLogs table")
    headers, source_rows = matches[0].get("headers"), matches[0].get("rowSet")
    required = {"PLAYER_ID", "TEAM_ID", "GAME_ID", "GAME_DATE", "MATCHUP", "MIN"}
    if not isinstance(headers, list) or len(headers) != len(set(headers)) or not required.issubset(headers):
        raise ValueError("incomplete player game headers")
    if not isinstance(source_rows, list) or len(source_rows) > 5000:
        raise ValueError("player game batch exceeds bounded rows")
    rows = []
    for values in source_rows:
        if not isinstance(values, (list, tuple)) or len(values) != len(headers):
            raise ValueError("invalid player game row shape")
        source = dict(zip(headers, values, strict=True))
        if source.get("SEASON_YEAR", season) != season:
            raise ValueError("source game season mismatch")
        seconds = _seconds(source["MIN"])
        if seconds == 0:
            continue
        statistics = {field: _number(source.get(field.upper()), integer=True)
                      for field in GAME_STAT_FIELDS if field != "seconds"}
        statistics["seconds"] = seconds
        game_id = str(source["GAME_ID"]).zfill(10)
        matchup = source["MATCHUP"]
        if not isinstance(matchup, str) or not matchup.strip():
            raise ValueError("missing game matchup")
        if source.get("WL") not in (None, "", "W", "L"):
            raise ValueError("invalid game outcome")
        percentage = _number(source.get("FG_PCT"))
        if percentage is not None and percentage > 1:
            raise ValueError("invalid field goal percentage")
        entry = GameLogEntryDTO(game_id=game_id, game_date=_game_date(source["GAME_DATE"]),
            matchup=matchup, wl=source.get("WL") or "N/A", min=round(seconds / 60),
            **{field: statistics[field] for field in ("pts", "reb", "ast", "stl", "blk")},
            fg_pct=percentage, season_type=competition, season_id=season,
            game_badge=BADGES[competition])
        rows.append(PlayerGameRow(player_id=source["PLAYER_ID"], team_id=source["TEAM_ID"],
            season=season, competition=competition, entry=entry, statistics=statistics))
    return PlayerGameBatch(**window.model_dump(exclude={"rows"}), rows=rows)
