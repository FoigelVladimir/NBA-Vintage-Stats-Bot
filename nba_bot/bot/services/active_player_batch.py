"""One official league request replaces nightly per-player fan-out."""
from nba_api.stats.endpoints import leaguedashplayerstats

from bot.schemas.stats import PlayerSeasonStatsDTO


async def fetch_active_season_batch(transport, season):
    def fetch():
        return leaguedashplayerstats.LeagueDashPlayerStats(season=season,
            season_type_all_star="Regular Season", per_mode_detailed="Totals",
            proxy=transport._proxy, timeout=10).get_dict()
    raw = await transport._execute_with_resilience(fetch)
    table = next((row for row in raw.get("resultSets", []) if row.get("name") == "LeagueDashPlayerStats"), None)
    if table is None:
        raise ValueError("missing season verification table")
    headers = table["headers"]
    required = {"PLAYER_ID", "GP", "PTS", "REB", "AST", "FGM", "FGA", "FG3M", "FG3A", "FTM", "FTA"}
    if not required.issubset(headers):
        raise ValueError("incomplete official season totals")
    result = {}
    for data in table["rowSet"]:
        row = dict(zip(headers, data, strict=True))
        pid, gp = int(row["PLAYER_ID"]), int(row["GP"])
        if pid <= 0 or pid in result or gp < 0 or gp > 82:
            raise ValueError("invalid player identity or games played")
        if any(row[field] is None or row[field] < 0 for field in required - {"PLAYER_ID"}):
            raise ValueError("invalid official season totals")
        if gp == 0:
            continue
        fields = {key.lower() + "_per_game": row[key] / gp for key in
                  ("PTS", "REB", "AST", "FGM", "FGA", "FG3M", "FG3A", "FTM", "FTA")}
        for key in ("MIN", "STL", "BLK", "OREB", "DREB", "TOV", "PF", "PLUS_MINUS"):
            if row.get(key) is not None:
                field = "plus_minus" if key == "PLUS_MINUS" else key.lower()
                fields[field + "_per_game"] = row[key] / gp
        for made, attempted, percentage in (("FGM", "FGA", "fg_pct"),
                                           ("FG3M", "FG3A", "fg3_pct"), ("FTM", "FTA", "ft_pct")):
            if row[made] > row[attempted]:
                raise ValueError("invalid official shooting totals")
            fields[percentage] = row[made] / row[attempted] if row[attempted] else None
        result[pid] = PlayerSeasonStatsDTO(season=season, gp=gp, **fields)
    return result
