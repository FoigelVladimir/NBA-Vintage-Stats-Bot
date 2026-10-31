"""Application history reads from the configured SQLite database only."""
import sqlite3
import json
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps

_NO_READ_SCOPE = object()
_history_connection = ContextVar("history_connection", default=_NO_READ_SCOPE)


def _reader(*, pooled=True):
    from bot.database.archive_read_repository import _connect

    active = _history_connection.get()
    if active is not _NO_READ_SCOPE:
        return active, False
    return (_connect() if pooled else _connect(pooled=False)), True


@contextmanager
def _history_read_scope():
    """One connection for a synchronous logical read, owned by its calling thread."""
    connection, owned = _reader(pooled=True)
    token = _history_connection.set(connection)
    try:
        yield
    finally:
        _history_connection.reset(token)
        if owned and connection is not None:
            connection.close()


def scoped_history_read(function):
    @wraps(function)
    def read(*args, **kwargs):
        with _history_read_scope():
            return function(*args, **kwargs)
    return read


def rows(sql, parameters=()):
    connection, owned = _reader()
    if connection is None:
        return []
    try:
        return [dict(row) for row in connection.execute(sql, parameters)]
    except sqlite3.OperationalError as exc:
        # Isolated test databases need not include every archive table.
        if "no such table" in str(exc):
            return []
        raise
    finally:
        if owned:
            connection.close()


def official_final(season):
    found=rows('SELECT f.*,COALESCE(r.score,f.score) AS accepted_score FROM archive_official_finals f LEFT JOIN archive_official_finals_resolution r USING(season) WHERE f.season=? AND (f.status=\'accepted\' OR r.season IS NOT NULL)',(season,))
    return found[0] if found else None


def honors(season, award_type):
    return rows("SELECT * FROM historical_honors_rosters WHERE season=? AND award_type=? "
                "ORDER BY team_num, id", (season, award_type))


def all_nba(season):
    from bot.schemas.archive import AllNBATeamDTO, AllNBAPlayerDTO
    records = honors(season, "all_nba")
    return [AllNBATeamDTO(season=season, team_number=number, players=[
        AllNBAPlayerDTO(player_id=r["player_id"], full_name=r["player_name"],
                       position=r["position"], team_abbreviation=r["team_tri"])
        for r in records if r["team_num"] == number])
        for number in sorted({r["team_num"] for r in records})]


def _honor_player(row):
    from bot.schemas.archive import AllStarPlayerPerformanceDTO
    # A selection record proves membership, not any game statistics.
    return AllStarPlayerPerformanceDTO(
        player_id=row["player_id"], full_name=row["player_name"],
        team_name=row["team_tri"], team_abbreviation=row["team_tri"],
        position=row["position"], **{key: None for key in (
            "pts", "reb", "ast", "stl", "blk", "tov", "fgm", "fga", "fg3m", "fg3a", "ftm", "fta")})


def all_defensive(season):
    from bot.schemas.archive import AllDefensiveTeamDTO
    records = honors(season, "all_defensive")
    if not records:
        return None
    return AllDefensiveTeamDTO(season=season,
        first_team=[_honor_player(r) for r in records if r["team_num"] == 1],
        second_team=[_honor_player(r) for r in records if r["team_num"] == 2])


def all_rookie(season):
    from bot.schemas.archive import AllRookieTeamDTO
    records = honors(season, "all_rookie")
    first = [_honor_player(r) for r in records if r["team_num"] == 1]
    return AllRookieTeamDTO(season=season, players=first,
        second_team=[_honor_player(r) for r in records if r['team_num'] == 2]) if records else None


@scoped_history_read
def season_awards(season):
    from bot.schemas.archive import SeasonAwardsDTO
    records = rows("SELECT * FROM season_archives WHERE season_id=?", (season,))
    row = records[0] if records else {}
    values = {key: row.get(field) or None for key, field in (
        ("mvp", "season_mvp"), ("finals_mvp", "finals_mvp"), ("scoring_leader", "scoring_leader"))}
    final_awards = rows("SELECT COALESCE(p.full_name,a.player_name) AS player_name FROM archive_event_awards a LEFT JOIN players p ON p.id=a.player_id WHERE a.event='finals_mvp' AND a.season=? ORDER BY player_name",(season,))
    if final_awards:
        values['finals_mvp'] = '/'.join(r['player_name'] for r in final_awards)
    aliases = {'dpoy':'dpoy', 'roy':'roty', 'smoy':'sixth_man', 'mip':'mip', 'clutch_poy':'clutch_poy'}
    for award, field in aliases.items():
        winners = rows('SELECT player_name FROM historical_season_awards WHERE season=? AND award=?', (season,award))
        values[field] = '/'.join(r['player_name'] for r in winners) or None
    for event, field in dict(aliases,mvp='mvp').items():
        observed=rows('SELECT COALESCE(p.full_name,a.player_name) AS player_name FROM archive_event_awards a LEFT JOIN players p ON p.id=a.player_id WHERE a.event=? AND a.season=? ORDER BY player_name',(event,season))
        if observed:
            values[field]='/'.join(r['player_name'] for r in observed)
    coaches = rows('SELECT coach_name FROM archive_season_coaches WHERE season=?', (season,))
    if coaches:
        values['coty'] = coaches[0]['coach_name']
    scoring = rows('SELECT player_name,ppg FROM archive_scoring_leaders WHERE season=?', (season,))
    if scoring:
        values['scoring_leader'] = scoring[0]['player_name']
        values['scoring_ppg'] = scoring[0]['ppg']
    values = {key: None if isinstance(value, str) and value.strip().casefold() in
              ('tbd', 'n/a', 'unknown', 'нет данных', '—', '-') else value for key, value in values.items()}
    star = rows("SELECT recipient_names_json FROM archive_all_star_mvp_selection WHERE season=? AND status='accepted'", (season,))
    if star:
        values['all_star_mvp'] = '/'.join(json.loads(star[0]['recipient_names_json']))
    return SeasonAwardsDTO(season=season, **values) if any(values.values()) else None


def all_star(season):
    from bot.schemas.archive import AllStarGameSummaryDTO
    from bot.schemas.archive import resolve_all_star_format
    from bot.analytics.rules.all_star_history import ASG_NOT_ESTABLISHED
    metadata = rows('SELECT * FROM archive_all_star_metadata WHERE season=?', (season,))
    if int(season[:4]) < 1950 or (metadata and metadata[0]['status'] != 'played'):
        return AllStarGameSummaryDTO(season=season, team_1_name='', team_2_name='', mvp_name='',
            status=metadata[0]['status'] if metadata else ASG_NOT_ESTABLISHED,
            format_type=resolve_all_star_format(season))
    records = rows("SELECT * FROM historical_all_star_games WHERE season=?", (season,))
    selections = rows('SELECT * FROM archive_all_star_selections WHERE season=? ORDER BY team_name,player_name', (season,))
    award = rows("SELECT player_name,player_id FROM archive_event_awards WHERE event='all_star_mvp' AND season=? ORDER BY player_name",(season,))
    award_name = '/'.join(r['player_name'] for r in award)
    award_id = award[0]['player_id'] if len(award)==1 else None
    selected_mvp = rows('SELECT * FROM archive_all_star_mvp_selection WHERE season=?', (season,))
    if selected_mvp:
        selected = selected_mvp[0]
        award_name = '/'.join(json.loads(selected['recipient_names_json'])) if selected['status'] == 'accepted' else ''
        award_id = selected['player_id'] if selected['status'] == 'accepted' else None
    if not records and selections:
        from bot.schemas.archive import AllStarConferenceRosterDTO
        groups = {}
        for r in selections:
            group = groups.setdefault(r['team_name'], AllStarConferenceRosterDTO(conference=r['team_name']))
            group.selections.append(_honor_player(dict(r, team_tri=r['team_name'],position='—')))
        labels = list(groups)
        return AllStarGameSummaryDTO(season=season, team_1_name=labels[0],
            team_2_name=labels[1] if len(labels)>1 else '', mvp_name=award_name, mvp_player_id=award_id, status='selections_only',
            rosters=groups, injury_notes=None)
    if not records:
        from bot.schemas.operations import current_season
        return AllStarGameSummaryDTO(season=season, team_1_name="", team_2_name="",
            team_1_score=None, team_2_score=None, mvp_name="",
            status='asg_upcoming' if season >= current_season() else 'unavailable',
            format_type=resolve_all_star_format(season))
    row = records[0]
    from bot.schemas.archive import AllStarConferenceRosterDTO
    members = rows("SELECT * FROM historical_all_star_rosters WHERE season=? ORDER BY id", (season,))
    rosters = {}
    for label in {r["team_name"] for r in members}:
        groups = {True: [], False: [], None: []}
        for r in members:
            if r["team_name"] == label:
                groups[None if r['is_starter'] is None else bool(r["is_starter"])].append(_honor_player(dict(r,
                    player_name=r["player_name"], team_tri=label, position="—")))
        rosters[label] = AllStarConferenceRosterDTO(conference=label,
            starters=groups[True], reserves=groups[False], selections=groups[None])
    for r in selections:
        group=rosters.setdefault(r['team_name'],AllStarConferenceRosterDTO(conference=r['team_name']))
        if not any(member.player_id == r['player_id'] and member.full_name == r['player_name']
                   for member in group.all_players):
            group.selections.append(_honor_player(dict(r,team_tri=r['team_name'],position='—')))
    results=rows('SELECT * FROM archive_all_star_results WHERE season=? ORDER BY game_id',(season,))
    bracket='\n'.join(f"{r['stage']}: {r['team_home']} {r['home_score']}–{r['away_score']} {r['team_away']}" for r in results) or None
    return AllStarGameSummaryDTO(season=season, rosters=rosters or None,
        format_type=resolve_all_star_format(season),
        team_1_name=row["team_1_name"], team_2_name=row["team_2_name"],
        team_1_score=row["team_1_score"], team_2_score=row["team_2_score"],
        mvp_name=award_name if selected_mvp else award_name or row["mvp_name"] or "",
        mvp_player_id=award_id if selected_mvp else award_id or row["mvp_player_id"],tournament_bracket=bracket)


@scoped_history_read
def team_identity(team_id, season=None):
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    year = now.year if now.month >= 7 else now.year - 1
    active = f"{year}-{(year+1)%100:02d}"
    if season and season != active:
        end_year = int(str(season)[:4]) + 1
        records = rows('SELECT team_id,team_name,team_tricode FROM archive_team_season_identity WHERE team_id=? AND season=?', (team_id,season))
        if not records:
            records = rows("SELECT team_id,team_name,team_tricode FROM archive_team_identity "
                       "WHERE team_id=? AND last_seen_season=?", (team_id, end_year))
    else:
        records = rows("SELECT id AS team_id,full_name AS team_name,abbreviation AS team_tricode "
                       "FROM teams WHERE id=?", (team_id,))
    # Ambiguous eras are unknown; never choose a current name for a historical season.
    unique = {(r["team_name"], r["team_tricode"]) for r in records}
    if len(unique) != 1:
        return None
    result = records[0]
    metadata = rows('SELECT city FROM archive_team_season_metadata WHERE season=? AND team_id=? AND team_name=?',
                    (season or active, team_id, result['team_name']))
    if len(metadata) == 1:
        result['city'] = metadata[0]['city']
    return result


def team_id_by_name(name):
    clean = str(name or "").strip().casefold()
    if not clean:
        return None
    connection, owned = _reader()
    if connection is None:
        return None
    records = []
    try:
        for table, id_column, name_column, code_column in (
            ("archive_team_identity", "team_id", "team_name", "team_tricode"),
            ("archive_team_season_identity", "team_id", "team_name", "team_tricode"),
            ("teams", "id", "full_name", "abbreviation"),
        ):
            # Filter ordinary NBA names before materializing Python rows. SQLite's
            # NOCASE is ASCII-only: retain non-ASCII/control strings as candidates
            # for the exact Python casefold check below (including ambiguous IDs).
            try:
                records.extend(dict(row) for row in connection.execute(
                    f"SELECT {id_column} AS team_id,{name_column} AS team_name,"
                    f"{code_column} AS team_tricode FROM {table} WHERE "
                    f"COALESCE({name_column},'None') COLLATE NOCASE=? OR "
                    f"COALESCE({code_column},'') COLLATE NOCASE=? OR "
                    f"{name_column} GLOB '*[^ -~]*' OR {code_column} GLOB '*[^ -~]*'",
                    (clean, clean),
                ))
            except sqlite3.OperationalError as exc:
                if "no such table" not in str(exc):
                    raise
    finally:
        if owned:
            connection.close()
    ids = {r["team_id"] for r in records if clean in (
        str(r["team_name"]).casefold(), str(r["team_tricode"] or "").casefold())}
    return next(iter(ids)) if len(ids) == 1 else None


def _game_log_records(cursor, season, limit):
    """Consume at most the original 500-row query, stopping at enough valid games."""
    import re

    selected, seen = [], set()
    for row in cursor:
        ident=str(row['game_id']).lstrip('0')
        year=row['season_end_year']
        if re.fullmatch(r'[234]\d{7}', ident):
            yy = int(ident[1:3])
            encoded = (1900 if yy >= 46 else 2000) + yy + 1
            if abs(encoded - year) <= 1:
                year = encoded
        if year != int(season[:4]) + 1:
            continue
        raw = json.loads(row["raw_values_json"])
        minutes = str(row["minutes_raw"] or "").strip()
        if not minutes or not row["game_date"] or raw.get("comment") or row["game_id"] in seen:
            continue
        try:
            minutes_value = (float(minutes.split(":")[0]) + float(minutes.split(":")[1]) / 60
                             if ":" in minutes else float(minutes))
        except ValueError:
            continue
        seen.add(row["game_id"])
        selected.append((dict(row), raw, minutes_value))
        if len(selected) >= limit:
            break
    return selected


def game_log(player_id, season, season_type="Regular Season", limit=100):
    """Read the selected dated game archive; never mix sources or include DNPs."""
    from bot.schemas.stats import GameLogEntryDTO
    if not season or season_type not in ("Regular Season", "Playoffs"):
        return []
    # Without ANALYZE, SQLite can prefer the source-only UNIQUE index and scan
    # millions of game observations for every empty/recent season. The importer
    # already supplies a much narrower (season, player, game) index. Legacy and
    # small fixture databases may not have it, so retain the unhinted fallback.
    with _history_read_scope():
        indexed = rows("SELECT 1 FROM sqlite_master WHERE type='index' "
                       "AND tbl_name='candidate_game_player_observation' "
                       "AND name='ix_candidate_game_player'")
        hint = " INDEXED BY ix_candidate_game_player" if indexed else ""
        connection = _history_connection.get()
        if connection is None:
            return []
        try:
            cursor = connection.execute(
                "SELECT season_end_year,game_id,game_date,raw_values_json,minutes_raw,"
                "field_goals_made,field_goals_attempted,points,rebounds,assists,steals,blocks "
                "FROM candidate_game_player_observation" + hint + " WHERE season_end_year IN (?,?,?) "
                "AND player_id=? AND source_id='eoin_v515' AND source_competition_label=? "
                "ORDER BY game_date DESC, observation_id DESC LIMIT 500",
                (int(season[:4]),int(season[:4])+1,int(season[:4])+2,str(player_id),season_type),
            )
        except sqlite3.OperationalError as exc:
            if "no such table" in str(exc):
                return []
            raise
        try:
            records = _game_log_records(cursor, season, limit)
        finally:
            cursor.close()

    result = []
    for row, raw, minutes_value in records:
        made, attempted = row["field_goals_made"], row["field_goals_attempted"]
        own = " ".join(filter(None, (raw.get("playerteamCity"), raw.get("playerteamName"))))
        opponent = " ".join(filter(None, (raw.get("opponentteamCity"), raw.get("opponentteamName"))))
        home = raw.get("home")
        separator = " vs. " if home == "1" else " @ " if home == "0" else " / "
        def metric(name):
            value = row[name]
            return int(value) if value is not None else None
        result.append(GameLogEntryDTO(
            game_id=str(row["game_id"]).zfill(10), game_date=row["game_date"][:10],
            matchup=own + separator + opponent, wl={"1": "W", "0": "L"}.get(raw.get("win"), "—"),
            min=round(minutes_value), pts=metric("points"), reb=metric("rebounds"),
            ast=metric("assists"), stl=metric("steals"), blk=metric("blocks"),
            fg_pct=made / attempted if made is not None and attempted else None,
            season_type=season_type, season_id=season,
            game_badge="🏆 ПО" if season_type == "Playoffs" else "🏀 РЕГ"))
    return result
