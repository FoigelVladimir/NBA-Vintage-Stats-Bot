"""Historical playoff series from the primary database only."""
import logging
from bot.schemas.archive import PlayoffsSeriesEntryDTO, SeasonPlayoffsSummaryDTO, PlayoffGroupGameDTO
logger = logging.getLogger(__name__)
PLAYOFFS_HISTORICAL_REGISTRY = {}
CURATED_PLAYOFFS_SERIES = {}


def resolve_team_tricode(name: str, season: str | None = None) -> str | None:
    """Resolve a unique dated database identity; never guess from a current club."""
    from bot.database.primary_history import rows
    if season:
        found = rows('SELECT team_name,team_tricode FROM archive_team_season_identity WHERE season=?', (season,))
    else:
        found = rows('SELECT full_name AS team_name,abbreviation AS team_tricode FROM teams')
    labels = {r['team_tricode'] for r in found if name.casefold() in
              (r['team_name'].casefold(), r['team_tricode'].casefold())}
    return next(iter(labels)) if len(labels)==1 else None

def build_playoffs_summary(season: str, champion: str = "", runner_up: str = "", finals_score: str = "") -> SeasonPlayoffsSummaryDTO:
    """Read playoff series from the configured primary DB only."""
    clean = str(season).strip()
    series = []
    try:
        import sqlite3
        from bot.database.session import get_database_file_path
        db_path = get_database_file_path()
        if db_path is not None and db_path.is_file():
            with sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute(
                    "SELECT round_name, team_home_tri, team_away_tri, score, winner_tri "
                    "FROM historical_playoffs_series WHERE season=? ORDER BY round_order, id",
                    (clean,),
                ).fetchall()
            series = [PlayoffsSeriesEntryDTO(
                round_name=str(row["round_name"]), team_1=str(row["team_home_tri"]),
                team_2=str(row["team_away_tri"]), score=str(row["score"]),
                winner=str(row["winner_tri"]),
            ) for row in rows]
    except Exception as exc:
        logger.debug("Primary DB playoff lookup failed: %s", exc)
    from bot.database.primary_history import official_final, team_identity, rows as primary_rows
    exclusions = {frozenset((r['team1'], r['team2'])) for r in primary_rows(
        'SELECT team1,team2 FROM guide_series_exclusions WHERE season=?', (clean,))}
    series = [entry for entry in series if frozenset((entry.team_1, entry.team_2)) not in exclusions]
    final=official_final(clean)
    if final:
        champion=final['champion_name']
        finals_score=final['accepted_score']
        if not any(s.round_name=='NBA Finals' for s in series):
            labels=[]
            for ident,name in ((final['champion_team_id'],final['champion_name']),
                               (final['runner_up_team_id'],final['runner_up_name'])):
                identity=team_identity(ident,clean) if ident else None
                labels.append(identity['team_tricode'] if identity else name)
            series.append(PlayoffsSeriesEntryDTO(round_name='NBA Finals',team_1=labels[0],team_2=labels[1],score=finals_score,winner=labels[0]))
    group_games = [PlayoffGroupGameDTO(**dict(r)) for r in primary_rows(
        'SELECT group_name AS "group",date,team_1,team_2,score_1,score_2,status FROM archive_playoff_group_games WHERE season=? ORDER BY group_name,date', (clean,))]
    return SeasonPlayoffsSummaryDTO(
        season=clean, champion=champion or next((s.winner for s in series if s.round_name=='NBA Finals'),''),
        finals_score=finals_score or next((s.score for s in series if s.round_name=='NBA Finals'),''), series=series, group_games=group_games,
    )
