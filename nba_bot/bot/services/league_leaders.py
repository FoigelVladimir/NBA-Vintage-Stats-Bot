"""Use official qualified leader lists instead of guessing early-season thresholds.

NBA Stats Scope=S applies NBA statistical minimums and their exceptions. An
unqualified list must never be substituted if that request fails.
"""
from nba_api.stats.endpoints import leagueleaders

from bot.schemas.leaders import LeaderEntryDTO, LeagueLeadersDTO
from bot.services.nba_response_parsers import safe_extract_result_set

CATEGORIES = ("PTS", "REB", "AST", "FG_PCT", "FG3_PCT")


class LeagueLeadersService:
    def __init__(self, transport):
        self.transport = transport

    async def get(self, season):
        result = {}
        for category in CATEGORIES:
            def fetch():
                return leagueleaders.LeagueLeaders(season=season,
                    season_type_all_star="Regular Season", per_mode48="PerGame",
                    scope="S", stat_category_abbreviation=category,
                    proxy=self.transport._proxy, timeout=10).get_dict()
            raw = await self.transport._execute_with_resilience(fetch)
            table = safe_extract_result_set(raw, target_name="LeagueLeaders")
            if table.get("name") != "LeagueLeaders":
                raise ValueError("missing qualified league leaders response")
            headers = table["headers"]
            if len(headers) != len(set(headers)) or not {"PLAYER_ID", "PLAYER", "GP", category}.issubset(headers):
                raise ValueError("incomplete qualified leader columns")
            rows = [dict(zip(headers, row, strict=True)) for row in table["rowSet"]]
            ids = [int(row["PLAYER_ID"]) for row in rows]
            if len(ids) != len(set(ids)):
                raise ValueError("duplicate leader identity")
            entries = [LeaderEntryDTO(player_id=row["PLAYER_ID"], name=row["PLAYER"],
                games_played=row["GP"], value=row[category]) for row in rows]
            if category.endswith("PCT") and any(entry.value > 1 for entry in entries):
                raise ValueError("invalid shooting percentage")
            result[category] = sorted(entries, key=lambda e: (-e.value, e.player_id))[:10]
        return LeagueLeadersDTO(season=season, categories=result)
