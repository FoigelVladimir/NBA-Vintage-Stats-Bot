import sqlite3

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
      INSERT INTO archive_player_id_crosswalk VALUES('sample01',100,'unique_name_candidate');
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
    assert "?" in rendered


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
