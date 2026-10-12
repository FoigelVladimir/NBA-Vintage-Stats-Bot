import sqlite3
import pytest

from bot.database.archive_read_repository import (
    get_archive_draft,
    get_player_career_stats,
    get_player_season_detail,
    get_player_season_summaries,
)
from bot.presentation.grid_formatter import format_draft_page
from bot.schemas.archive import DraftPickDTO, SeasonDraftDTO


def _archive_db(path):
    connection = sqlite3.connect(path)
    connection.executescript("""
      CREATE TABLE archive_player_id_crosswalk(
        bref_player_id TEXT, nba_person_id INTEGER, mapping_status TEXT
      );
      INSERT INTO archive_player_id_crosswalk VALUES('sample01',100,'verified_biography_match');
      CREATE TABLE candidate_player_season_stats(
        season_end_year INTEGER, league TEXT, bref_player_id TEXT, player_name TEXT,
        team_code TEXT, games INTEGER, minutes INTEGER, field_goals INTEGER,
        field_goal_attempts INTEGER, field_goal_pct REAL, three_pointers INTEGER,
        three_point_attempts INTEGER, three_point_pct REAL, free_throws INTEGER,
        free_throw_attempts INTEGER, free_throw_pct REAL, offensive_rebounds INTEGER,
        defensive_rebounds INTEGER, rebounds INTEGER, assists INTEGER, steals INTEGER,
        blocks INTEGER, turnovers INTEGER, personal_fouls INTEGER, points INTEGER
      );
      INSERT INTO candidate_player_season_stats VALUES
        (2001,'NBA','sample01','Sample Player','LAL',20,600,80,160,.5,10,30,.333,40,50,.8,15,45,60,50,NULL,NULL,20,30,210),
        (2002,'NBA','sample01','Sample Player','2TM',30,900,120,240,.5,20,60,.333,60,75,.8,22,68,90,75,NULL,NULL,30,45,320),
        (2002,'NBA','sample01','Sample Player','NYK',10,300,40,80,.5,7,21,.333,20,25,.8,7,23,30,25,NULL,NULL,10,15,100),
        (2002,'NBA','sample01','Sample Player','LAL',20,600,80,160,.5,13,39,.333,40,50,.8,15,45,60,50,NULL,NULL,20,30,220);
      CREATE TABLE candidate_draft_pick(
        observation_id INTEGER, season_end_year INTEGER, league TEXT, overall_pick INTEGER,
        round_number INTEGER, team_label TEXT, player_name TEXT, bref_player_id TEXT,
        college_or_affiliation TEXT
      );
      INSERT INTO candidate_draft_pick VALUES(1,2002,'NBA',NULL,NULL,'LAL','Sample Player','sample01','Sample U');
      CREATE TABLE archive_team_identity(
        team_id INTEGER, team_name TEXT, team_tricode TEXT, last_seen_season INTEGER
      );
      INSERT INTO archive_team_identity VALUES(1,'Los Angeles Lakers','LAL',2025);
    """)
    connection.commit()
    connection.close()


def test_primary_archive_reads_unique_id_and_preserves_unknown_fields(tmp_path):
    path = tmp_path / "primary.sqlite"
    _archive_db(path)

    seasons = get_player_season_summaries(100, database_path=path)
    assert [(row.season_id, row.gp, row.pts_per_game) for row in seasons] == [
        ("2001-02", 30, round(320 / 30, 1)),
        ("2000-01", 20, 10.5),
    ]
    detail = get_player_season_detail(100, "2001-02", database_path=path)
    assert detail is not None
    assert detail.gp == 30
    assert detail.pts_per_game == round(320 / 30, 1)
    assert detail.traded_teams == ["LAL", "NYK"]
    assert detail.stl_per_game is None

    career = get_player_career_stats(100, database_path=path)
    assert career is not None
    assert career.gp_total == 50
    assert career.pts_total == 530
    assert career.stl_total is None


def test_name_only_candidate_does_not_publish_another_players_archive(tmp_path):
    path = tmp_path / "unverified.sqlite"
    _archive_db(path)
    with sqlite3.connect(path) as connection:
        connection.execute("UPDATE archive_player_id_crosswalk SET mapping_status='unique_name_candidate'")
    assert get_player_career_stats(100, database_path=path) is None
    assert get_player_season_summaries(100, database_path=path) is None


@pytest.mark.parametrize("collision", [False, True])
def test_identity_requires_unique_complete_independent_season_counts(tmp_path, collision):
    from bot.database.archive_identity import NBA_FIELDS, fingerprint_links
    path = tmp_path / "fingerprints.sqlite"
    _archive_db(path)
    with sqlite3.connect(path) as db:
        db.execute("UPDATE archive_player_id_crosswalk SET mapping_status='unique_name_candidate'")
        if collision:
            db.execute("INSERT INTO candidate_player_season_stats SELECT season_end_year,league,'another01',player_name,team_code,games,minutes,field_goals,field_goal_attempts,field_goal_pct,three_pointers,three_point_attempts,three_point_pct,free_throws,free_throw_attempts,free_throw_pct,offensive_rebounds,defensive_rebounds,rebounds,assists,steals,blocks,turnovers,personal_fouls,points FROM candidate_player_season_stats WHERE season_end_year=2001")
        db.execute("CREATE TABLE nba_stats_player_boxscores(person_id INTEGER,season INTEGER,game_id TEXT,season_type_id TEXT,minutes TEXT," + ",".join(field + " INTEGER" for field in NBA_FIELDS) + ")")
        totals = (210, 80, 160, 10, 30, 40, 50, 60, 50)
        for i in range(20):
            values = [total // 20 + (i < total % 20) for total in totals]
            db.execute("INSERT INTO nba_stats_player_boxscores VALUES(" + ",".join("?" for _ in range(14)) + ")",
                (100, 2001, f"00200{i:05d}", "2", "10:00", *values))
    links = fingerprint_links(str(path.resolve()))
    assert (("sample01", 100) in links) is not collision
    assert (get_player_career_stats(100, database_path=path) is not None) is not collision


@pytest.mark.parametrize("matching_seasons", [1, 2])
def test_early_identity_needs_two_seasons_despite_unrecorded_minutes(tmp_path, matching_seasons):
    from bot.database.archive_identity import NBA_FIELDS, fingerprint_links
    path = tmp_path / "early.sqlite"
    _archive_db(path)
    with sqlite3.connect(path) as db:
        db.execute("UPDATE archive_player_id_crosswalk SET mapping_status='unique_name_candidate'")
        db.execute("UPDATE candidate_player_season_stats SET season_end_year=season_end_year-50,three_pointers=NULL,three_point_attempts=NULL")
        db.execute("CREATE TABLE nba_stats_player_boxscores(person_id INTEGER,season INTEGER,game_id TEXT,season_type_id TEXT,minutes TEXT," + ",".join(field + " INTEGER" for field in NBA_FIELDS) + ")")
        db.execute("CREATE TABLE candidate_game_player_observation(source_id TEXT,player_id TEXT,season_end_year INTEGER,game_id TEXT,minutes_raw TEXT,points INTEGER,field_goals_made INTEGER,rebounds INTEGER)")
        for year, gp, pts, fgm, reb in ((1951, 20, 210, 80, 60), (1952, 30, 320, 120, 90))[:matching_seasons]:
            for i in range(gp):
                counts = [total // gp + (i < total % gp) for total in (pts, fgm, reb)]
                db.execute("INSERT INTO candidate_game_player_observation VALUES(?,?,?,?,?,?,?,?)",
                    ("eoin_v515", "100", year, f"2{year % 100:02d}{i:05d}", "0.0", *counts))
    assert (("sample01", 100) in fingerprint_links(str(path.resolve()))) is (matching_seasons == 2)


def test_primary_archive_draft_keeps_unknown_pick_order_and_round(tmp_path):
    path = tmp_path / "primary.sqlite"
    _archive_db(path)

    draft = get_archive_draft(2002, database_path=path)
    assert draft is not None
    assert draft.picks[0].overall_pick is None
    assert draft.picks[0].round_num is None
    assert draft.picks[0].player_id == 100
    rendered = format_draft_page(draft, round_num=0)
    assert "Раунд не указан" in rendered
    assert "—" in rendered


def test_primary_archive_reads_baa_when_no_nba_draft_is_available(tmp_path):
    path = tmp_path / "primary.sqlite"
    _archive_db(path)
    connection = sqlite3.connect(path)
    connection.execute(
        "INSERT INTO candidate_draft_pick VALUES(2,1947,'BAA',1,1,'BOS','Another Player',NULL,'College')"
    )
    connection.commit()
    connection.close()

    draft = get_archive_draft(1947, database_path=path)
    assert draft is not None
    assert draft.league == "BAA"
    assert draft.picks[0].source_league == "BAA"
