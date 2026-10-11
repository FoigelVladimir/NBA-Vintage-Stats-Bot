"""Refresh active careers from official regular-season totals, excluding preseason."""
from typing import TYPE_CHECKING
import math

from nba_api.stats.endpoints import commonplayerinfo, playercareerstats
from pydantic import JsonValue, TypeAdapter

from bot.schemas.stats import PlayerCareerStatsDTO

if TYPE_CHECKING:
    from bot.services.nba_api_adapter import NBAApiAdapter


class CareerAbsenceUnconfirmedError(ValueError):
    """The official response does not prove absence of regular-season games."""


def parse_career_totals(raw: dict[str, JsonValue], player_id: int, *,
                        no_games_confirmed: bool = False) -> PlayerCareerStatsDTO:
    tables = raw.get("resultSets")
    if not isinstance(tables, list):
        raise ValueError("missing career tables")
    table = next((item for item in tables if isinstance(item, dict)
                  and item.get("name") == "CareerTotalsRegularSeason"), None)
    if table is None:
        raise ValueError("missing regular-season career totals")
    headers = TypeAdapter(list[str]).validate_python(table.get("headers"))
    rows = TypeAdapter(list[list[JsonValue]]).validate_python(table.get("rowSet"))
    required = {"PLAYER_ID", "GP", "PTS", "REB", "AST", "FGM", "FGA", "FG3M", "FG3A", "FTM", "FTA"}
    if not required.issubset(headers):
        raise ValueError("incomplete or ambiguous career totals")
    if not rows and no_games_confirmed:
        return PlayerCareerStatsDTO(no_regular_season_games=True)
    if len(rows) != 1:
        raise ValueError("empty career needs identity and no-games confirmation")
    row = dict(zip(headers, rows[0], strict=True))
    def number(column: str) -> float:
        value = row.get(column)
        if isinstance(value, bool) or not isinstance(value, (float, int)):
            raise ValueError("missing numeric career field: " + column)
        if not math.isfinite(value) or value < 0:
            raise ValueError("invalid career field: " + column)
        return float(value)
    identity, gp = number("PLAYER_ID"), number("GP")
    if identity != player_id or gp != int(gp):
        raise ValueError("invalid career identity or GP")
    if gp == 0:
        if any(number(column) != 0 for column in required - {"PLAYER_ID", "GP"}):
            raise ValueError("zero games with nonzero career totals")
        return PlayerCareerStatsDTO(no_regular_season_games=True)
    metrics: dict[str, float | int | None] = {"gp_total": int(gp)}
    for column in ("PTS", "REB", "AST", "MIN", "STL", "BLK"):
        if column in required or row.get(column) is not None:
            total = number(column)
            metrics[column.lower() + "_total"] = total
            metrics[column.lower() + "_per_game"] = total / gp
    for made, attempted, field in (("FGM", "FGA", "fg_pct"),
                                   ("FG3M", "FG3A", "fg3_pct"), ("FTM", "FTA", "ft_pct")):
        hits, tries = number(made), number(attempted)
        if hits > tries:
            raise ValueError("career makes exceed attempts")
        metrics[field] = hits / tries if tries else None
    return PlayerCareerStatsDTO.model_validate(metrics)


async def fetch_active_career(transport: "NBAApiAdapter", player_id: int) -> PlayerCareerStatsDTO:
    def fetch() -> dict[str, JsonValue]:
        value = playercareerstats.PlayerCareerStats(player_id=player_id,
            per_mode36="Totals", proxy=transport._proxy, timeout=10).get_dict()
        return TypeAdapter(dict[str, JsonValue]).validate_python(value)
    raw = await transport._execute_with_resilience(fetch)
    tables = raw.get("resultSets", [])
    empty = any(isinstance(table, dict) and table.get("name") == "CareerTotalsRegularSeason"
                and table.get("rowSet") == [] for table in tables) if isinstance(tables, list) else False
    confirmed = False
    if empty:
        def biography() -> dict[str, JsonValue]:
            return TypeAdapter(dict[str, JsonValue]).validate_python(
                commonplayerinfo.CommonPlayerInfo(player_id=player_id, proxy=transport._proxy,
                    timeout=10).get_dict())
        identity_response = await transport._execute_with_resilience(biography)
        for table in identity_response.get("resultSets", []):
            if not isinstance(table, dict) or table.get("name") != "CommonPlayerInfo":
                continue
            headers = TypeAdapter(list[str]).validate_python(table.get("headers"))
            rows = TypeAdapter(list[list[JsonValue]]).validate_python(table.get("rowSet"))
            if len(rows) == 1:
                identity = dict(zip(headers, rows[0], strict=True))
                confirmed = identity.get("PERSON_ID") == player_id and identity.get("GAMES_PLAYED_FLAG") == "N"
    if empty and not confirmed:
        raise CareerAbsenceUnconfirmedError("empty career lacks official no-games confirmation")
    return parse_career_totals(raw, player_id, no_games_confirmed=confirmed)
