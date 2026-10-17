"""Read historical facts from the archive tables embedded in the primary DB."""
from __future__ import annotations

import re
import sqlite3
from collections import defaultdict
from pathlib import Path
from typing import Literal, overload

from sqlalchemy.pool import PoolProxiedConnection
from sqlalchemy.ext.asyncio import AsyncEngine

from bot.schemas.archive import DraftPickDTO, SeasonDraftDTO
from bot.schemas.stats import (
    PlayerBioDTO,
    PlayerCareerStatsDTO,
    PlayerSeasonStatsDTO,
    PlayerSeasonSummaryDTO,
)


def _database_path() -> Path | None:
    from bot.database.session import engine

    database = engine.url.database
    if database in (None, "", ":memory:"):
        return None
    path = Path(database)
    if not path.is_absolute():
        from bot.config import BASE_DIR

        path = BASE_DIR / path
    return path


@overload
def _connect(path: Path | None = None, *, pooled: Literal[False]) -> sqlite3.Connection | None: ...


@overload
def _connect(path: Path | None = None, *, pooled: Literal[True] = True) -> sqlite3.Connection | PoolProxiedConnection | None: ...


@overload
def _connect(path: Path | None = None, *, pooled: bool) -> sqlite3.Connection | PoolProxiedConnection | None: ...


def _connect(path: Path | None = None, *, pooled: bool = True) -> sqlite3.Connection | PoolProxiedConnection | None:
    # Reuse schema/page/statement caches for ordinary readers too. External
    # source files still get standalone connections, closed by their caller.
    db_path = path or _database_path()
    if db_path is None or not db_path.is_file():
        return None
    if pooled:
        from bot.database.session import engine
        from bot.database.archive_reader_pool import open_archive_reader

        configured = engine.url.database
        if isinstance(engine, AsyncEngine) and configured not in (None, "", ":memory:"):
            configured_path = Path(configured)
            if configured_path == db_path or configured_path.resolve() == db_path.resolve():
                return open_archive_reader(engine.sync_engine, db_path)
    uri = db_path.resolve().as_uri() + "?mode=ro"
    connection = sqlite3.connect(uri, uri=True, timeout=5)
    connection.row_factory = sqlite3.Row
    return connection


def _bref_player_id(connection: sqlite3.Connection | PoolProxiedConnection, player_id: int) -> str | None:
    from bot.database.archive_identity import linked_by_fingerprint, source_identities
    if player_id < 0:
        if connection.execute("SELECT 1 FROM sqlite_master WHERE name='archive_player_identity'").fetchone():
            identities = {r[0] for r in connection.execute('SELECT bref_player_id FROM archive_player_identity WHERE internal_id=?', (player_id,))}
            if identities:
                return next(iter(identities)) if len(identities) == 1 else None
        database = connection.execute("PRAGMA database_list").fetchone()[2]
        return source_identities(database).get(player_id) if database else None
    if not connection.execute("SELECT 1 FROM sqlite_master WHERE name='archive_player_id_crosswalk'").fetchone():
        return None
    rows = connection.execute(
        "SELECT bref_player_id,mapping_status FROM archive_player_id_crosswalk "
        "WHERE nba_person_id=? AND mapping_status IN ('verified_biography_match','unique_name_candidate')",
        (str(player_id),),
    ).fetchall()
    proven = {row["bref_player_id"] for row in rows if
              row["mapping_status"] == "verified_biography_match" or
              linked_by_fingerprint(connection, row["bref_player_id"], player_id)}
    # Never choose the first of contradictory, independently confirmed subjects.
    if len(proven) != 1:
        return None
    bref = next(iter(proven))
    candidates = connection.execute("SELECT nba_person_id,mapping_status FROM archive_player_id_crosswalk WHERE bref_player_id=? AND nba_person_id IS NOT NULL", (bref,)).fetchall()
    confirmed_ids = {int(r[0]) for r in candidates if r[1] == "verified_biography_match" or
                     (r[1] == "unique_name_candidate" and linked_by_fingerprint(connection, bref, int(r[0])))}
    return bref if confirmed_ids == {player_id} else None


def _season_label(end_year: int) -> str:
    return f"{end_year - 1}-{end_year % 100:02d}"


def get_source_player_bio(player_id: int) -> PlayerBioDTO | None:
    """A source-qualified negative identity must never borrow an NBA biography."""
    if player_id >= 0:
        return None
    connection = _connect()
    if connection is None:
        return None
    try:
        bref = _bref_player_id(connection, player_id)
        if not bref:
            return None
        row = connection.execute("SELECT * FROM candidate_player WHERE bref_player_id=?", (bref,)).fetchone()
        if row is None:
            return None
        inches, pounds = row["height_inches"], row["weight_pounds"]
        height = f"{inches * .0254:.2f} м ({inches // 12}'{inches % 12}\")" if inches else "N/A"
        weight = f"{round(pounds * .45359237)} кг ({pounds} lbs)" if pounds else "N/A"
        return PlayerBioDTO(player_id=player_id, name=row["full_name"], position=row["position"] or "N/A",
            height=height, weight=weight, college_or_country=row["college"] or "N/A", photo_url="",
            is_active=None, team_name="Архивная запись", nba_status="unconfirmed")
    finally:
        connection.close()


def _season_end_year(season: str) -> int | None:
    match = re.fullmatch(r"(\d{4})-(\d{2})", season or "")
    if not match:
        return None
    start, short_end = map(int, match.groups())
    return start + 1 if (start + 1) % 100 == short_end else None


def _stat_rows(connection: sqlite3.Connection | PoolProxiedConnection, bref_id: str, end_year: int | None = None):
    sql = "SELECT * FROM candidate_player_season_stats WHERE bref_player_id=? AND league IN ('NBA','BAA')"
    args: list[object] = [bref_id]
    if end_year is not None:
        sql += " AND season_end_year=?"
        args.append(end_year)
    sql += " ORDER BY season_end_year, team_code"
    return connection.execute(sql, args).fetchall()


def _aggregate(rows: list[sqlite3.Row]) -> tuple[sqlite3.Row | None, list[str]]:
    if not rows:
        return None, []
    team_codes = sorted({
        row["team_code"] for row in rows
        if row["team_code"] and not re.fullmatch(r"\d+TM|TOT", row["team_code"].upper())
    })
    aggregate = [row for row in rows if re.fullmatch(r"\d+TM|TOT", (row["team_code"] or "").upper())]
    if aggregate:
        # A multi-team total row is the authoritative season total; do not sum it with its stints.
        return aggregate[0], team_codes
    if len(rows) == 1:
        return rows[0], team_codes

    # Older source partitions can lack an explicit TOT row. Sum totals only when every stint has a value.
    summed_fields = {
        "games", "games_started", "minutes", "field_goals", "field_goal_attempts",
        "three_pointers", "three_point_attempts", "two_pointers", "two_point_attempts",
        "free_throws", "free_throw_attempts", "offensive_rebounds", "defensive_rebounds",
        "rebounds", "assists", "steals", "blocks", "turnovers", "personal_fouls", "points",
    }
    values: dict[str, object] = {}
    for field in rows[0].keys():
        if field in summed_fields:
            field_values = [row[field] for row in rows]
            values[field] = sum(field_values) if all(value is not None for value in field_values) else None
        else:
            values[field] = None
    # Keep a dict-like sqlite Row substitute for the common reader below.
    return _Row(values), team_codes


class _Row(dict):
    """Small mapping with sqlite3.Row-compatible string indexing."""


def get_player_season_summaries(
    player_id: int, *, database_path: Path | None = None
) -> list[PlayerSeasonSummaryDTO] | None:
    connection = _connect(database_path)
    if connection is None:
        return None
    try:
        bref_id = _bref_player_id(connection, player_id)
        if not bref_id:
            return None
        grouped: dict[int, list[sqlite3.Row]] = defaultdict(list)
        for row in _stat_rows(connection, bref_id):
            grouped[row["season_end_year"]].append(row)
        results = []
        for year in sorted(grouped, reverse=True):
            row, teams = _aggregate(grouped[year])
            if row is None:
                continue
            gp = row["games"]
            if gp is None:
                continue
            results.append(PlayerSeasonSummaryDTO(
                season_id=_season_label(year),
                team_abbreviation="/".join(teams) if teams else (row["team_code"] or "NBA"),
                gp=int(gp),
                pts_per_game=(round(row["points"] / gp, 1) if gp and row["points"] is not None else None),
                reb_per_game=(round(row["rebounds"] / gp, 1) if gp and row["rebounds"] is not None else None),
                ast_per_game=(round(row["assists"] / gp, 1) if gp and row["assists"] is not None else None),
                is_traded=len(teams) > 1,
                traded_teams=teams if len(teams) > 1 else [],
            ))
        return results or None
    finally:
        connection.close()


def get_player_season_detail(
    player_id: int, season: str, *, database_path: Path | None = None
) -> PlayerSeasonStatsDTO | None:
    end_year = _season_end_year(season)
    if end_year is None:
        return None
    connection = _connect(database_path)
    if connection is None:
        return None
    try:
        bref_id = _bref_player_id(connection, player_id)
        if not bref_id:
            return None
        rows = _stat_rows(connection, bref_id, end_year)
        row, teams = _aggregate(rows)
        if row is None:
            return None
        gp = row["games"]
        def per_game(field: str):
            value = row[field]
            return round(value / gp, 1) if value is not None and gp else None
        observed = {
            "gp": gp, "minutes": row["minutes"], "points": row["points"],
            "rebounds": row["rebounds"], "offensive_rebounds": row["offensive_rebounds"],
            "defensive_rebounds": row["defensive_rebounds"], "assists": row["assists"],
            "steals": row["steals"], "blocks": row["blocks"], "turnovers": row["turnovers"],
            "personal_fouls": row["personal_fouls"], "field_goals": row["field_goals"],
            "field_goal_attempts": row["field_goal_attempts"],
            "three_pointers": row["three_pointers"],
            "three_point_attempts": row["three_point_attempts"],
            "free_throws": row["free_throws"], "free_throw_attempts": row["free_throw_attempts"],
        }
        aliases = {'minutes':'min', 'points':'pts', 'rebounds':'reb', 'offensive_rebounds':'oreb',
            'defensive_rebounds':'dreb', 'assists':'ast', 'steals':'stl', 'blocks':'blk',
            'turnovers':'tov', 'personal_fouls':'pf', 'field_goals':'fgm', 'field_goal_attempts':'fga',
            'three_pointers':'fg3m', 'three_point_attempts':'fg3a', 'free_throws':'ftm', 'free_throw_attempts':'fta'}
        available = frozenset('gp' if key == 'gp' else aliases[key]+'_per_game'
            for key, value in observed.items() if value is not None)
        return PlayerSeasonStatsDTO(
            season=season,
            available_fields=available,
            team_abbreviation="/".join(teams) if teams else (row["team_code"] or "TOT"),
            gp=gp,
            min_per_game=per_game("minutes"),
            pts_per_game=per_game("points"),
            reb_per_game=per_game("rebounds"),
            oreb_per_game=per_game("offensive_rebounds"),
            dreb_per_game=per_game("defensive_rebounds"),
            ast_per_game=per_game("assists"),
            stl_per_game=per_game("steals"),
            blk_per_game=per_game("blocks"),
            tov_per_game=per_game("turnovers"),
            pf_per_game=per_game("personal_fouls"),
            fgm_per_game=per_game("field_goals"),
            fga_per_game=per_game("field_goal_attempts"),
            fg3m_per_game=per_game("three_pointers"),
            fg3a_per_game=per_game("three_point_attempts"),
            ftm_per_game=per_game("free_throws"),
            fta_per_game=per_game("free_throw_attempts"),
            fg_pct=row["field_goal_pct"],
            fg3_pct=row["three_point_pct"],
            ft_pct=row["free_throw_pct"],
            is_traded=len(teams) > 1,
            traded_teams=teams if len(teams) > 1 else [],
        )
    finally:
        connection.close()


def get_player_career_metric_inputs(player_id: int, *, database_path: Path | None = None) -> PlayerSeasonStatsDTO | None:
    """Career rates from complete season totals, never from averaged percentages."""
    connection = _connect(database_path)
    if connection is None:
        return None
    try:
        bref_id = _bref_player_id(connection, player_id)
        if not bref_id:
            return None
        grouped = defaultdict(list)
        for row in _stat_rows(connection, bref_id):
            grouped[row['season_end_year']].append(row)
        records = [_aggregate(group)[0] for group in grouped.values()]
        if not records or any(r['games'] is None for r in records):
            return None
        gp = sum(r['games'] for r in records)
        if not gp:
            return None
        aliases = {'minutes':'min', 'points':'pts', 'rebounds':'reb', 'offensive_rebounds':'oreb',
            'defensive_rebounds':'dreb', 'assists':'ast', 'steals':'stl', 'blocks':'blk',
            'turnovers':'tov', 'personal_fouls':'pf', 'field_goals':'fgm', 'field_goal_attempts':'fga',
            'three_pointers':'fg3m', 'three_point_attempts':'fg3a', 'free_throws':'ftm', 'free_throw_attempts':'fta'}
        values = {'season':'Career', 'gp':gp, 'team_abbreviation':'Все клубы карьеры'}
        for field, alias in aliases.items():
            numbers = [r[field] for r in records]
            values[alias+'_per_game'] = sum(numbers)/gp if all(n is not None for n in numbers) else None
        values['available_fields'] = frozenset(k for k,v in values.items() if v is not None)
        return PlayerSeasonStatsDTO(**values)
    finally:
        connection.close()


def get_player_archive_draft(player_id: int) -> str | None:
    connection = _connect()
    if connection is None:
        return None
    try:
        bref_id = _bref_player_id(connection, player_id)
        if not bref_id or not connection.execute("SELECT 1 FROM sqlite_master WHERE name='candidate_draft_pick'").fetchone():
            return None
        records = connection.execute("SELECT DISTINCT season_end_year, round_number, overall_pick FROM candidate_draft_pick WHERE bref_player_id=? AND league IN ('NBA','BAA')", (bref_id,)).fetchall()
        if len(records) != 1:
            return None
        r = records[0]
        return f"{r['season_end_year']} · раунд {r['round_number'] if r['round_number'] is not None else 'неизвестен'} · общий пик {r['overall_pick'] if r['overall_pick'] is not None else 'неизвестен'}"
    finally:
        connection.close()


def get_player_archive_advanced(player_id: int, season: str):
    """Explicit B-Ref season rates, selected from the season total row only."""
    from bot.schemas.stats import PlayerAdvancedStatsDTO
    connection = _connect()
    if connection is None:
        return None
    try:
        impact = get_player_impact(player_id, season, connection=connection)
        if season != 'Career':
            impact.update(get_player_on_off(player_id, season, connection=connection))
        if season == 'Career':
            usage = connection.execute('SELECT usage FROM archive_player_career_usage WHERE player_id=? AND complete=1', (player_id,)).fetchone() if connection.execute("SELECT 1 FROM sqlite_master WHERE name='archive_player_career_usage'").fetchone() else None
            return PlayerAdvancedStatsDTO(season='Career', usg_pct=usage[0] if usage else None, **impact) if impact or usage else None
        bref_id = _bref_player_id(connection, player_id)
        year = _season_end_year(season)
        if not bref_id or year is None or not connection.execute("SELECT 1 FROM sqlite_master WHERE name='bref_advanced'").fetchone():
            return PlayerAdvancedStatsDTO(season=season, **impact) if impact else None
        records = connection.execute("SELECT * FROM bref_advanced WHERE player_id=? AND season=? AND lg IN ('NBA','BAA')",(bref_id,str(year))).fetchall()
        totals = [r for r in records if re.fullmatch(r'\d+TM|TOT',r['team'] or '')]
        selected = totals if totals else records
        if len(selected) != 1:
            return PlayerAdvancedStatsDTO(season=season, **impact) if impact else None
        def number(field, divisor=1):
            try:
                return float(selected[0][field])/divisor
            except (TypeError, ValueError):
                return None
        fields = {'PER':'per','ORB%':'orb_percent','DRB%':'drb_percent','TRB%':'trb_percent',
                  'AST%':'ast_percent','STL%':'stl_percent','BLK%':'blk_percent','TOV%':'tov_percent',
                  'OWS':'ows','DWS':'dws','WS':'ws','WS/48':'ws_48','OBPM':'obpm',
                  'DBPM':'dbpm','BPM':'bpm','VORP':'vorp'}
        extra = {name:value for name,column in fields.items() if (value := number(column)) is not None}
        return PlayerAdvancedStatsDTO(season=season, ts_pct=number('ts_percent'),usg_pct=number('usg_percent',100),
                                      archive_metrics=extra, **impact)
    finally:
        connection.close()


def get_player_on_off(player_id: int, season: str, *, connection=None) -> dict:
    """BRef PBP team differentials per 100 possessions, never a career mean."""
    if season == 'Career':
        return {}
    own = connection is None
    connection = connection or _connect()
    if connection is None:
        return {}
    try:
        bref_id, year = _bref_player_id(connection, player_id), _season_end_year(season)
        if not bref_id or not year or not connection.execute("SELECT 1 FROM sqlite_master WHERE name='bref_player_play_by_play'").fetchone():
            return {}
        rows = connection.execute("SELECT * FROM bref_player_play_by_play WHERE player_id=? AND season=? AND lg IN ('NBA','BAA')", (bref_id, str(year))).fetchall()
        totals = [r for r in rows if re.fullmatch(r'\d+TM|TOT', r['team'] or '')]
        rows = totals or rows
        if len(rows) != 1:
            return {}
        import math
        result = {}
        for field, column in [('on_court_net_rating', 'on_court_plus_minus_per_100_poss'),
                              ('on_off_differential', 'net_plus_minus_per_100_poss')]:
            try:
                value = float(rows[0][column])
            except (TypeError, ValueError):
                continue
            if math.isfinite(value):
                result[field] = value
        if 'on_court_net_rating' in result and 'on_off_differential' in result:
            result['off_court_net_rating'] = round(result['on_court_net_rating'] - result['on_off_differential'], 3)
        return result
    finally:
        if own:
            connection.close()


def get_player_impact(player_id: int, season: str, *, connection=None) -> dict:
    """Derived +/- retains exact observed coverage, even for partial careers."""
    own = connection is None
    connection = connection if connection is not None else _connect()
    if connection is None:
        return {}
    try:
        if not connection.execute("SELECT 1 FROM sqlite_master WHERE name='archive_player_impact'").fetchone():
            return {}
        records=connection.execute('SELECT * FROM archive_player_impact WHERE player_id=?' +
            ('' if season=='Career' else ' AND season=?') + ' ORDER BY season',
            (player_id,) if season=='Career' else (player_id,season)).fetchall()
        if not records:
            return {}
        games=sum(r['games'] for r in records)
        expected=records[0]['expected_games'] if season!='Career' else None
        if season=='Career':
            career=get_player_career_stats(player_id, connection=connection)
            expected=career.gp_total if career else None
        complete=all(r['complete'] for r in records) and games==expected
        period=records[0]['season'] if len(records)==1 else records[0]['season']+' — '+records[-1]['season']
        note=f'±: {period}; {games}' + (f' из {expected}' if expected is not None else '') + ' матчей с подтверждённой метрикой.'
        if not complete:
            note+=' Покрытие неполное; это среднее только по указанным матчам.'
        return dict(plus_minus_per_game=sum(r['plus_minus']*r['games'] for r in records)/games,
                    impact_coverage_note=note, impact_complete=complete)
    finally:
        if own:
            connection.close()


def get_player_career_stats(
    player_id: int, *, database_path: Path | None = None, connection=None
) -> PlayerCareerStatsDTO | None:
    own = connection is None
    connection = connection if connection is not None else _connect(database_path)
    if connection is None:
        return None
    try:
        bref_id = _bref_player_id(connection, player_id)
        if not bref_id:
            return None
        grouped: dict[int, list[sqlite3.Row]] = defaultdict(list)
        for row in _stat_rows(connection, bref_id):
            grouped[row["season_end_year"]].append(row)
        rows = [_aggregate(season_rows)[0] for _, season_rows in sorted(grouped.items())]
        rows = [row for row in rows if row is not None]
        if not rows:
            return None

        def total(field: str):
            values = [row[field] for row in rows]
            return sum(values) if values and all(value is not None for value in values) else None

        gp, points, rebounds, assists = (
            total(field) for field in ("games", "points", "rebounds", "assists")
        )
        # Do not present an incomplete career aggregate as an exact total.
        if not gp or points is None:
            return None

        minutes = total("minutes")
        steals = total("steals")
        blocks = total("blocks")

        def career_percentage(made_field: str, attempt_field: str):
            made, attempts = total(made_field), total(attempt_field)
            return round(made / attempts, 3) if made is not None and attempts else None

        fg_pct = career_percentage("field_goals", "field_goal_attempts")
        ft_pct = career_percentage("free_throws", "free_throw_attempts")
        # A career 3P% is shown only where the archive has a complete value for every season.
        fg3_pct = career_percentage("three_pointers", "three_point_attempts")
        # Validate the imported NBA/BAA season set against the source catalogue.
        complete_fields = None
        if connection.execute("SELECT 1 FROM sqlite_master WHERE name='bref_player_season_info'").fetchone():
            expected = {int(r[0]) for r in connection.execute(
                "SELECT DISTINCT season FROM bref_player_season_info WHERE player_id=? AND lg IN ('NBA','BAA')", (bref_id,)) if str(r[0]).isdigit()}
            imported = {int(row['season_end_year']) for row in rows}
            metrics = dict(gp_total=gp, pts_total=points, reb_total=rebounds, ast_total=assists,
                min_total=minutes, stl_total=steals, blk_total=blocks,
                fg_pct=fg_pct, fg3_pct=fg3_pct, ft_pct=ft_pct)
            complete_fields = frozenset(k for k,v in metrics.items() if v is not None) if expected and imported == expected else frozenset()
        return PlayerCareerStatsDTO(
            complete_fields=complete_fields,
            data_source="local_archive",
            covered_seasons=tuple(_season_label(year) for year in sorted(grouped)),
            coverage_note="Архивные итоги по указанным сезонам; свежесть официальной карьеры не подтверждена.",
            gp_total=int(gp),
            min_total=minutes,
            pts_total=float(points),
            reb_total=float(rebounds) if rebounds is not None else None,
            ast_total=float(assists) if assists is not None else None,
            stl_total=steals,
            blk_total=blocks,
            fg_pct=fg_pct,
            fg3_pct=fg3_pct,
            ft_pct=ft_pct,
            pts_per_game=round(points / gp, 1),
            reb_per_game=round(rebounds / gp, 1) if rebounds is not None else None,
            ast_per_game=round(assists / gp, 1) if assists is not None else None,
            stl_per_game=round(steals / gp, 1) if steals is not None else None,
            blk_per_game=round(blocks / gp, 1) if blocks is not None else None,
            min_per_game=round(minutes / gp, 1) if minutes is not None else None,
        )
    finally:
        if own:
            connection.close()


def get_archive_draft(
    draft_year: int, *, season: str | None = None, database_path: Path | None = None
) -> SeasonDraftDTO | None:
    if draft_year == 1946:
        draft_year = 1947
    connection = _connect(database_path)
    if connection is None:
        return None
    try:
        if not connection.execute("SELECT 1 FROM sqlite_master WHERE name='candidate_draft_pick'").fetchone():
            return None
        draft_columns = {r[1] for r in connection.execute('PRAGMA table_info(candidate_draft_pick)')}
        round_column = 'round_pick' if 'round_pick' in draft_columns else 'NULL AS round_pick'
        rows = connection.execute(
            f"SELECT observation_id,league,overall_pick,round_number,{round_column},team_label,player_name,"
            "bref_player_id,college_or_affiliation FROM candidate_draft_pick "
            "WHERE season_end_year=? AND league IN ('NBA','BAA') "
            "ORDER BY CASE league WHEN 'NBA' THEN 0 ELSE 1 END, overall_pick IS NULL, overall_pick, observation_id",
            (draft_year,),
        ).fetchall()
        if not rows:
            return None
        leagues = {row["league"] for row in rows}
        league = "NBA" if "NBA" in leagues else "BAA"
        rows = [row for row in rows if row["league"] == league]
        round_offsets = {}
        for number in {r['round_number'] for r in rows if r['round_number'] is not None}:
            picks_in_round = [r['overall_pick'] for r in rows if r['round_number'] == number]
            if all(p is not None for p in picks_in_round) and len(set(picks_in_round)) == len(picks_in_round):
                ordered = sorted(picks_in_round)
                if ordered == list(range(ordered[0], ordered[-1]+1)):
                    round_offsets[number] = ordered[0]-1
        team_lookup: dict[str, sqlite3.Row] = {}
        for team in connection.execute(
            "SELECT team_id,team_name,team_tricode FROM archive_team_identity "
            "ORDER BY last_seen_season DESC"
        ):
            team_lookup.setdefault(team["team_name"].strip().casefold(), team)
            if team["team_tricode"]:
                team_lookup.setdefault(team["team_tricode"].strip().casefold(), team)
        picks = []
        for row in rows:
            player_id = None
            if row["bref_player_id"]:
                mapping = connection.execute(
                    "SELECT nba_person_id,mapping_status FROM archive_player_id_crosswalk "
                    "WHERE bref_player_id=? AND mapping_status IN ('verified_biography_match','unique_name_candidate')",
                    (row["bref_player_id"],),
                ).fetchone()
                from bot.database.archive_identity import linked_by_fingerprint
                if mapping and mapping["nba_person_id"] is not None and (mapping["mapping_status"] == "verified_biography_match" or linked_by_fingerprint(
                        connection, row["bref_player_id"], mapping["nba_person_id"])):
                    player_id = mapping["nba_person_id"]
            if player_id is None and connection.execute("SELECT 1 FROM sqlite_master WHERE name='archive_player_identity'").fetchone():
                identity = connection.execute('SELECT internal_id FROM archive_player_identity WHERE source_key=?',
                    (row['bref_player_id'] or f"draft:{draft_year}:{row['observation_id']}",)).fetchone()
                if identity:
                    player_id = identity[0]
            if player_id is None and row["bref_player_id"]:
                from bot.database.archive_identity import internal_id
                player_id = internal_id(row["bref_player_id"])
            label = (row["team_label"] or "").strip()
            team_id = None
            team_name, team_tri = label or "Team not identified", None
            if label:
                resolved = team_lookup.get(label.casefold())
                if resolved:
                    team_id, team_name, team_tri = resolved["team_id"], resolved["team_name"], resolved["team_tricode"]
                elif len(label) <= 3:
                    team_tri = label.upper()
            picks.append(DraftPickDTO(
                overall_pick=row["overall_pick"],
                round_pick=row["round_pick"] if row["round_pick"] is not None else (
                    row['overall_pick']-round_offsets[row['round_number']]
                    if row['round_number'] in round_offsets else None),
                round_num=row["round_number"],
                team_id=team_id,
                team_name=team_name,
                team_tri=team_tri,
                player_id=player_id,
                player_name=row["player_name"],
                organization=row["college_or_affiliation"] or "",
                source_league=league,
            ))
        season_label = season or f"{draft_year}-{(draft_year + 1) % 100:02d}"
        return SeasonDraftDTO(season=season_label, draft_year=draft_year, picks=picks, league=league)
    finally:
        connection.close()
