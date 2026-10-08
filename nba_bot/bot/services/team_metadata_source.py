"""Independent, on-demand classification of a contemporary NBA team."""
from nba_api.stats.endpoints.teaminfocommon import TeamInfoCommon
from bot.schemas.team import TeamMetadataDTO


class TeamMetadataSource:
    async def fetch(self, transport, team_id: int, season: str) -> TeamMetadataDTO:
        from bot.services.nba_api_adapter import NBA_HEADERS, safe_extract_result_set

        def request():
            return TeamInfoCommon(team_id=team_id, season_nullable=season, proxy=transport._proxy,
                                  headers=NBA_HEADERS, timeout=10).get_dict()

        raw = await transport._execute_with_resilience(request)
        table = safe_extract_result_set(raw, "TeamInfoCommon")
        rows = [dict(zip(table.get("headers", []), row)) for row in table.get("rowSet", [])]
        matches = [row for row in rows if row.get("TEAM_ID") == team_id]
        if len(matches) != 1:
            raise ValueError("team metadata identity mismatch")
        row = matches[0]
        if row.get("SEASON_YEAR") is not None and str(row["SEASON_YEAR"]) != season:
            raise ValueError("team metadata season mismatch")
        conference, division = row.get("TEAM_CONFERENCE"), row.get("TEAM_DIVISION")
        divisions = {"East": {"Atlantic", "Central", "Southeast"},
                     "West": {"Northwest", "Pacific", "Southwest"}}
        if conference not in divisions or division not in divisions[conference]:
            raise ValueError("team metadata classification is unavailable")
        return TeamMetadataDTO(team_id=team_id, conference=conference, division=division)
