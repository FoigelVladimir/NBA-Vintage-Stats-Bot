"""One official advanced league response covers all active player cards."""
import math
from typing import TYPE_CHECKING
from nba_api.stats.endpoints import leaguedashplayerstats
from pydantic import JsonValue, TypeAdapter

from bot.schemas.stats import PlayerAdvancedStatsDTO

if TYPE_CHECKING:
    from bot.services.nba_api_adapter import NBAApiAdapter


async def fetch_active_advanced_batch(transport: "NBAApiAdapter", season: str) -> dict[int, PlayerAdvancedStatsDTO]:
    def fetch() -> dict[str, JsonValue]:
        value = leaguedashplayerstats.LeagueDashPlayerStats(season=season,
            season_type_all_star="Regular Season", measure_type_detailed_defense="Advanced",
            per_mode_detailed="PerGame", proxy=transport._proxy, timeout=10).get_dict()
        return TypeAdapter(dict[str, JsonValue]).validate_python(value)
    raw = await transport._execute_with_resilience(fetch)
    table = next((item for item in raw.get("resultSets", []) if item.get("name") == "LeagueDashPlayerStats"), None)
    if table is None or not {"PLAYER_ID", "GP", "TS_PCT", "EFG_PCT", "USG_PCT"}.issubset(table["headers"]):
        raise ValueError("missing official advanced player columns")
    result: dict[int, PlayerAdvancedStatsDTO] = {}
    seen: set[int] = set()
    fields = {"TS_PCT": "ts_pct", "EFG_PCT": "efg_pct", "USG_PCT": "usg_pct",
        "PIE": "pie", "OFF_RATING": "off_rating", "DEF_RATING": "def_rating",
        "NET_RATING": "net_rating", "AST_TO": "ast_to_tov"}
    for values in table["rowSet"]:
        row = dict(zip(table["headers"], values, strict=True))
        pid, gp = int(row["PLAYER_ID"]), int(row["GP"])
        if pid <= 0 or pid in seen or not 0 <= gp <= 82:
            raise ValueError("invalid advanced player identity or GP")
        seen.add(pid)
        if not gp:
            continue
        metrics: dict[str, float | str | None] = {"season": season}
        for column, field in fields.items():
            value = row.get(column)
            if value is not None:
                number = float(value)
                if not math.isfinite(number) or (column in ("TS_PCT", "EFG_PCT", "USG_PCT") and number < 0) or (column == "USG_PCT" and number > 1):
                    raise ValueError("invalid official advanced metric")
                metrics[field] = number
        result[pid] = PlayerAdvancedStatsDTO.model_validate(metrics)
    return result
