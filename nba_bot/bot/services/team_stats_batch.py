"""Official daily advanced metrics for all NBA teams in one request."""
import math
import re

from nba_api.stats.endpoints import leaguedashteamstats

from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry
from bot.schemas.operations import current_season
from bot.schemas.team import TeamAdvancedStatsDTO
from bot.schemas.team_ids import TEAM_ID_TO_ABBR


def _metric(value, *, signed=False, integer=False):
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValueError("boolean team metric")
    number = float(value)
    if not math.isfinite(number) or (not signed and number < 0):
        raise ValueError("invalid team metric")
    if integer and not number.is_integer():
        raise ValueError("fractional team count or rank")
    return int(number) if integer else number


def _table(raw, *, allow_empty=False):
    tables = raw.get("resultSets") if isinstance(raw, dict) else None
    matches = [table for table in tables or [] if isinstance(table, dict)
               and table.get("name") == "LeagueDashTeamStats"]
    if len(matches) != 1:
        raise ValueError("missing or ambiguous team statistics table")
    headers, rows = matches[0].get("headers"), matches[0].get("rowSet")
    if not isinstance(headers, list) or len(headers) != len(set(headers)) or not {"TEAM_ID", "TEAM_NAME", "GP", "W", "L"}.issubset(headers):
        raise ValueError("incomplete team statistics headers")
    if not isinstance(rows, list) or (len(rows) != 30 and not (allow_empty and len(rows) == 0)):
        raise ValueError("incomplete NBA team statistics coverage")
    result = {}
    for values in rows:
        if not isinstance(values, (list, tuple)) or len(values) != len(headers):
            raise ValueError("invalid team statistics row shape")
        row = dict(zip(headers, values, strict=True))
        team_id = _metric(row["TEAM_ID"], integer=True)
        if team_id is None or not 1610612737 <= team_id <= 1610612766 or team_id in result:
            raise ValueError("invalid or duplicate NBA team identity")
        result[team_id] = row
    return result


async def fetch_team_season_batch(transport, season, *, empty_teams=()):
    """Require a complete 30-team response; absent measures remain unknown."""
    if not re.fullmatch(r"\d{4}-\d{2}", season) or season[-2:] != f"{(int(season[:4]) + 1) % 100:02d}":
        raise ValueError("invalid team batch season")

    if empty_teams and (len(empty_teams) != 30
            or {team.team_id for team in empty_teams} != set(range(1610612737, 1610612767))
            or any(team.season != season or not team.is_preseason_empty for team in empty_teams)):
        raise ValueError("invalid zero-game team reference")

    def fetch(measure):
        return leaguedashteamstats.LeagueDashTeamStats(season=season,
            season_type_all_star="Regular Season", measure_type_detailed_defense=measure,
            per_mode_detailed="PerGame", league_id_nullable="00",
            proxy=transport._proxy, timeout=10).get_dict()

    advanced = _table(await transport._execute_with_resilience(lambda: fetch("Advanced")),
                      allow_empty=len(empty_teams) == 30)
    if not advanced:
        return list(empty_teams)
    basic = None
    if any("PTS" not in row for row in advanced.values()):
        basic = _table(await transport._execute_with_resilience(lambda: fetch("Base")))
        if basic.keys() != advanced.keys() or any("PTS" not in row for row in basic.values()):
            raise ValueError("incomplete baseline team statistics")
    result = []
    for team_id, row in advanced.items():
        if row.get("SEASON_YEAR", season) != season:
            raise ValueError("team statistics season mismatch")
        if not isinstance(row["TEAM_NAME"], str) or not row["TEAM_NAME"].strip():
            raise ValueError("missing team name")
        gp, wins, losses = (_metric(row[key], integer=True) for key in ("GP", "W", "L"))
        if None in (gp, wins, losses) or gp > 82 or wins + losses != gp:
            raise ValueError("invalid team games played or record")
        if basic is not None:
            baseline = basic[team_id]
            if baseline.get("SEASON_YEAR", season) != season or any(
                _metric(baseline[key], integer=True) != row[key] for key in ("GP", "W", "L")):
                raise ValueError("team baseline and advanced observations disagree")
        else:
            baseline = row
        metrics = {}
        for output, source in (("pace", "PACE"), ("ortg", "OFF_RATING"),
                               ("drtg", "DEF_RATING"), ("net_rating", "NET_RATING"),
                               ("pts_per_game", "PTS"), ("opp_pts_per_game", "OPP_PTS")):
            source_row = baseline if source in ("PTS", "OPP_PTS") else row
            value = _metric(source_row.get(source), signed=output == "net_rating")
            if gp and output in ("pace", "ortg", "drtg", "net_rating") and value is None:
                raise ValueError("unconfirmed advanced team metric")
            metrics[output] = value if gp else None
        for output, source in (("pace_rank", "PACE_RANK"), ("ortg_rank", "OFF_RATING_RANK"),
                               ("drtg_rank", "DEF_RATING_RANK")):
            rank = _metric(row.get(source), integer=True)
            if gp and rank is not None and not 1 <= rank <= 30:
                raise ValueError("invalid NBA metric rank")
            metrics[output] = rank if gp else None
        abbreviation = row.get("TEAM_ABBREVIATION")
        if not abbreviation:
            if season == current_season():
                abbreviation = TEAM_ID_TO_ABBR.get(team_id)
            else:
                dated = FranchiseLineageRegistry.get_team_identity(team_id, season).abbreviation
                abbreviation = dated if dated not in ('—', '') else None
        result.append(TeamAdvancedStatsDTO(team_id=team_id, team_name=row["TEAM_NAME"],
            team_abbreviation=abbreviation, season=season,
            is_preseason_empty=gp == 0, **metrics))
    return result
