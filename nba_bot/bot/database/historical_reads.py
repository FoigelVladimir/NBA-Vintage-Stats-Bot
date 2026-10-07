"""Configured, read-only compatibility access and shared historical row conversion."""
from contextlib import closing
import logging
from pathlib import Path
import sqlite3

from bot.schemas.archive import DraftPickDTO, PlayoffsSeriesEntryDTO, SeasonDraftDTO
from bot.schemas.team import LeagueStandingsDTO, TeamStandingEntryDTO

logger = logging.getLogger(__name__)


def read_rows(sql: str, parameters=()) -> list[dict]:
    from bot.database.session import engine
    database = engine.url.database
    if engine.url.get_backend_name() != "sqlite" or database in (None, "", ":memory:"):
        return []
    path = Path(database)
    if not path.is_file():
        return []
    try:
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as connection:
            connection.row_factory = sqlite3.Row
            return [dict(row) for row in connection.execute(sql, parameters).fetchall()]
    except sqlite3.Error as exc:
        logger.debug("Historical read unavailable: %s", exc)
        return []


def record(row) -> dict:
    return row if isinstance(row, dict) else {c.name: getattr(row, c.name) for c in row.__table__.columns}


def draft_from_rows(season, year, rows):
    return SeasonDraftDTO(season=season, draft_year=year, picks=[DraftPickDTO(
        overall_pick=int(r["overall_pick"]), round_num=int(r["round_num"]),
        team_id=int(r["team_id"] or 0), team_name=str(r["team_name"] or "NBA Team"),
        team_tri=str(r["team_tri"] or "NBA"), player_id=int(r["player_id"] or 0),
        player_name=str(r["player_name"]), organization=str(r["organization"] or "NCAA"))
        for r in map(record, rows)])


def playoff_series(rows):
    return [PlayoffsSeriesEntryDTO(round_name=str(r["round_name"]), team_1=str(r["team_home_tri"]),
        team_2=str(r["team_away_tri"]), score=str(r["score"]), winner=str(r["winner_tri"]))
        for r in map(record, rows)]


def standings_from_rows(season, rows):
    east, west = [], []
    for r in map(record, rows):
        entry = TeamStandingEntryDTO(**{key: r[key] for key in (
            "team_id", "team_name", "abbreviation", "conference", "rank", "wins", "losses", "win_pct")},
            **{key: str(r[key]) for key in ("games_back", "streak", "l10")},
            points_pg=r["points_pg"], opp_points_pg=r["opp_points_pg"])
        (east if r["conference"].lower() == "east" else west).append(entry)
    return LeagueStandingsDTO(season=season, east=east, west=west)


class HistoricalReader:
    """Async screen reads use repositories; rule modules retain source precedence."""
    def __init__(self, session):
        self.session = session

    async def player(self, player_id):
        from bot.database.repositories.player import PlayerRepository
        from bot.database.career_integrity import clean_career_record
        row = await PlayerRepository(self.session).get_by_id(player_id)
        return clean_career_record(record(row)) if row is not None else None

    async def _rows(self, fetch, *args):
        from sqlalchemy.exc import SQLAlchemyError
        try:
            return await fetch(*args)
        except SQLAlchemyError as exc:
            logger.debug("Historical repository unavailable: %s", exc)
            return []

    async def draft(self, season):
        from bot.database.repositories.draft_repository import DraftRepository
        from bot.analytics.rules.draft_history import get_historical_draft
        try:
            year = int(str(season).split("-")[0])
        except ValueError:
            return get_historical_draft(season, rows=[])
        rows = await self._rows(DraftRepository(self.session).get_by_year, year)
        return get_historical_draft(season, rows=rows)

    async def standings(self, season):
        from bot.database.repositories.standings_repository import StandingsRepository
        from bot.analytics.rules.standings_history import get_historical_standings
        clean = str(season).strip()
        query_season = f"{clean}-{(int(clean)+1)%100:02d}" if clean.isdigit() else clean
        rows = await self._rows(StandingsRepository(self.session).get_by_season, query_season)
        return get_historical_standings(season, rows=rows)

    async def playoffs(self, season, champion, runner_up, finals_score):
        from bot.database.repositories.playoffs_repository import PlayoffsRepository
        from bot.analytics.rules.playoffs_history import build_playoffs_summary
        rows = await self._rows(PlayoffsRepository(self.session).get_by_season, str(season).strip())
        return build_playoffs_summary(season, champion, runner_up, finals_score, rows=rows)
