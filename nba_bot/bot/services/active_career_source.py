"""Refresh active careers from official regular-season totals, excluding preseason."""
from typing import TYPE_CHECKING
import math

from nba_api.stats.endpoints import playercareerstats
from pydantic import JsonValue, TypeAdapter

from bot.schemas.stats import PlayerCareerStatsDTO

if TYPE_CHECKING:
    from bot.services.nba_api_adapter import NBAApiAdapter


def parse_career_totals(raw: dict[str, JsonValue], player_id: int) -> PlayerCareerStatsDTO:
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
    if not required.issubset(headers) or len(rows) != 1:
        raise ValueError("incomplete or ambiguous career totals")
    row = dict(zip(headers, rows[0], strict=True))
    def number(column: str) -> float:
        value = row.get(column)
        if isinstance(value, bool) or not isinstance(value, (float, int)):
            raise ValueError("missing numeric career field: " + column)
        if not math.isfinite(value) or value < 0:
            raise ValueError("invalid career field: " + column)
        return float(value)
    identity, gp = number("PLAYER_ID"), number("GP")
    if identity != player_id or gp != int(gp) or gp <= 0:
        raise ValueError("invalid career identity or GP")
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
    return parse_career_totals(raw, player_id)
