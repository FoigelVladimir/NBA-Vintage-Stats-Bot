"""Refresh active careers from official regular-season totals, excluding preseason."""

import logging
import math
import re
from typing import TYPE_CHECKING

from nba_api.stats.endpoints import commonplayerinfo, playercareerstats
from nba_api.stats.library.http import NBAStatsHTTP
from pydantic import JsonValue, TypeAdapter

from bot.schemas.stats import PlayerCareerStatsDTO

if TYPE_CHECKING:
    from bot.services.nba_api_adapter import NBAApiAdapter


class CareerAbsenceUnconfirmedError(ValueError):
    """The official response does not prove absence of regular-season games."""


def confirms_no_regular_games(raw: dict[str, JsonValue], player_id: int) -> bool:
    """The generic played flag includes preseason; season type 1 is preseason.

Accept an explicit no-games flag or an identity-matched biography whose complete
AvailableSeasons response contains ONLY preseason IDs. Empty/malformed season
lists and any regular/postseason/all-star season cannot prove absence.
    This independently confirms absence even if the career endpoint is missing.
    When that endpoint supplies a table, the caller also validates its headers.
"""
    tables = raw.get("resultSets")
    if not isinstance(tables, list):
        return False
    info = [t for t in tables if isinstance(t, dict) and t.get("name") == "CommonPlayerInfo"]
    if len(info) != 1:
        return False
    headers, rows = info[0].get("headers"), info[0].get("rowSet")
    if not isinstance(headers, list) or not isinstance(rows, list) or len(rows) != 1:
        return False
    if not isinstance(rows[0], list) or len(rows[0]) != len(headers) or not all(isinstance(h, str) for h in headers) or len(set(headers)) != len(headers):
        return False
    identity = dict(zip(headers, rows[0], strict=True))
    if identity.get("PERSON_ID") != player_id:
        return False
    if identity.get("GAMES_PLAYED_FLAG") == "N":
        return True
    if identity.get("GAMES_PLAYED_FLAG") != "Y":
        return False
    seasons = [t for t in tables if isinstance(t, dict) and t.get("name") == "AvailableSeasons"]
    if len(seasons) != 1 or seasons[0].get("headers") != ["SEASON_ID"]:
        return False
    available = seasons[0].get("rowSet")
    return bool(isinstance(available, list) and available and all(
        isinstance(row, list) and len(row) == 1 and isinstance(row[0], str)
        and re.fullmatch(r"1\d{4}", row[0]) and int(row[0][1:]) >= 1946
        for row in available))


def parse_career_totals(
    raw: dict[str, JsonValue], player_id: int, *, no_games_confirmed: bool = False
) -> PlayerCareerStatsDTO:
    tables = raw.get("resultSets")
    if not isinstance(tables, list):
        raise ValueError("missing career tables")
    table = next(
        (
            item
            for item in tables
            if isinstance(item, dict)
            and item.get("name") == "CareerTotalsRegularSeason"
        ),
        None,
    )
    if table is None:
        raise ValueError("missing regular-season career totals")
    headers = TypeAdapter(list[str]).validate_python(table.get("headers"))
    rows = TypeAdapter(list[list[JsonValue]]).validate_python(table.get("rowSet"))
    required = {
        "PLAYER_ID",
        "GP",
        "PTS",
        "REB",
        "AST",
        "FGM",
        "FGA",
        "FG3M",
        "FG3A",
        "FTM",
        "FTA",
    }
    if not required.issubset(headers):
        raise ValueError("incomplete or ambiguous career totals")
    if not rows and no_games_confirmed:
        return PlayerCareerStatsDTO(no_regular_season_games=True, data_source="nba_official")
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
        return PlayerCareerStatsDTO(no_regular_season_games=True, data_source="nba_official")
    metrics: dict[str, float | int | str | None] = {"gp_total": int(gp)}
    for column in ("PTS", "REB", "AST", "MIN", "STL", "BLK"):
        if column in required or row.get(column) is not None:
            total = number(column)
            metrics[column.lower() + "_total"] = total
            metrics[column.lower() + "_per_game"] = total / gp
    for made, attempted, field in (
        ("FGM", "FGA", "fg_pct"),
        ("FG3M", "FG3A", "fg3_pct"),
        ("FTM", "FTA", "ft_pct"),
    ):
        hits, tries = number(made), number(attempted)
        if hits > tries:
            raise ValueError("career makes exceed attempts")
        metrics[field] = hits / tries if tries else None
    metrics["data_source"] = "nba_official"
    return PlayerCareerStatsDTO.model_validate(metrics)


async def fetch_active_career(
    transport: "NBAApiAdapter", player_id: int
) -> PlayerCareerStatsDTO:
    def fetch() -> dict[str, JsonValue]:
        # Read validated raw JSON without SDK load_response: its required ancillary
        # tables can be absent even when the regular-season totals are usable.
        endpoint = playercareerstats.PlayerCareerStats(
            player_id=player_id,
            per_mode36="Totals",
            get_request=False,
            proxy=transport._proxy,
            timeout=10,
        )
        response = NBAStatsHTTP().send_api_request(
            endpoint=endpoint.endpoint,
            parameters=endpoint.parameters,
            headers=endpoint.headers,
            proxy=endpoint.proxy,
            timeout=endpoint.timeout,
        )
        return TypeAdapter(dict[str, JsonValue]).validate_python(response.get_dict())

    raw = await transport._execute_with_resilience(fetch)
    tables = raw.get("resultSets", [])
    empty = not raw or (
        any(
            isinstance(table, dict)
            and table.get("name") == "CareerTotalsRegularSeason"
            and table.get("rowSet") == []
            for table in tables
        )
        if isinstance(tables, list)
        else False
    )
    if not raw:
        logging.getLogger(__name__).warning(
            "Empty career response player=%s; checking official no-games evidence",
            player_id,
        )
    confirmed = False
    if empty:

        def biography() -> dict[str, JsonValue]:
            endpoint = commonplayerinfo.CommonPlayerInfo(
                player_id=player_id,
                get_request=False,
                proxy=transport._proxy,
                timeout=10,
            )
            response = NBAStatsHTTP().send_api_request(
                endpoint=endpoint.endpoint,
                parameters=endpoint.parameters,
                headers=endpoint.headers,
                proxy=endpoint.proxy,
                timeout=endpoint.timeout,
            )
            return TypeAdapter(dict[str, JsonValue]).validate_python(
                response.get_dict()
            )

        identity_response = await transport._execute_with_resilience(biography)
        confirmed = confirms_no_regular_games(identity_response, player_id)
    if empty and not confirmed:
        raise CareerAbsenceUnconfirmedError(
            "empty career lacks official no-games confirmation"
        )
    if not raw:
        # The JSON alone proves nothing. The separate identity-matched official
        # biography is affirmative evidence (N flag or ONLY preseason seasons).
        return PlayerCareerStatsDTO(no_regular_season_games=True, data_source="nba_official",
            no_games_evidence="official_identity_and_available_seasons",
            coverage_note="Отсутствие регулярных матчей подтверждено официальной биографией и доступными сезонами; карьерный endpoint не предоставил таблицу.")
    value = parse_career_totals(raw, player_id, no_games_confirmed=confirmed)
    if value.no_regular_season_games:
        value = value.model_copy(update={"no_games_evidence":
            "empty_regular_career_and_official_identity" if empty else "official_regular_career_gp_zero"})
    return value
