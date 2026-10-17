"""Historical standings from the primary database only."""
import logging
from contextlib import closing
from typing import Optional
from bot.schemas.team import LeagueStandingsDTO, TeamStandingEntryDTO
logger = logging.getLogger(__name__)
STANDINGS_HISTORICAL_REGISTRY = {}

def get_historical_standings(season: str, use_db: bool = True) -> Optional[LeagueStandingsDTO]:
    """Read historical standings from the configured database."""
    clean = str(season).strip()

    # Resolve start year
    start_year = None
    if clean.isdigit():
        start_year = int(clean)
        clean = f"{start_year}-{str(start_year + 1)[2:]}"
    elif "-" in clean:
        try:
            start_year = int(clean.split("-")[0])
        except Exception:
            pass

    # 1. Query the configured SQLite table historical_standings
    if use_db:
        try:
            from bot.database.archive_read_repository import _connect
            connection = _connect()
            if connection is not None:
                # sqlite3.Connection's context manager commits/rolls back but
                # does not close. Explicitly return this read-only pool lease.
                with closing(connection) as conn:
                    cur = conn.cursor()
                    rows = cur.execute(
                        "SELECT conference, rank, team_id, team_name, abbreviation, "
                        "wins, losses, win_pct, games_back, streak, l10, points_pg, opp_points_pg "
                        "FROM historical_standings WHERE season = ? "
                        "ORDER BY conference, rank IS NULL, rank ASC, win_pct DESC, wins DESC, team_name",
                        (clean,)
                    ).fetchall()
                    if rows:
                        east = []
                        west = []
                        unclassified = []
                        central = []
                        for r in rows:
                            entry = TeamStandingEntryDTO(
                                team_id=int(r["team_id"]),
                                team_name=str(r["team_name"]),
                                abbreviation=str(r["abbreviation"]),
                                conference=str(r["conference"]),
                                rank=int(r['rank']) if r['rank'] is not None else None,
                                wins=int(r["wins"]) if r["wins"] is not None else None,
                                losses=int(r["losses"]) if r["losses"] is not None else None,
                                win_pct=float(r["win_pct"]) if r["win_pct"] is not None else None,
                                games_back='-' if r['games_back'] in (None, '--') else str(r['games_back']),
                                streak=str(r["streak"]),
                                l10=str(r["l10"]),
                                points_pg=r["points_pg"],
                                opp_points_pg=r["opp_points_pg"],
                            )
                            if str(r["conference"]).lower() == "east":
                                east.append(entry)
                            elif str(r['conference']).lower() == 'west':
                                west.append(entry)
                            elif str(r["conference"]).lower() == "central":
                                central.append(entry)
                            else:
                                unclassified.append(entry)
                        if east or west or central or unclassified:
                            dto = LeagueStandingsDTO(season=clean, east=east, west=west, central=central, unclassified=unclassified)
                            return dto
        except Exception as exc:
            logger.debug("SQLite historical_standings lookup failed: %s", exc)

    # Missing data stays empty; JSON, curated lists and generated standings are not sources.
    return None
