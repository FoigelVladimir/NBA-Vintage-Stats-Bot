"""Release-independent data presentation and season-relative interpretations."""

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from bot.database.career_dto import local_career_dto
from bot.domain.metric_bands import derived_observation, metric_band, quartiles
from bot.handlers.player import format_bio_summary, format_career_view
from bot.presentation.season_sections import season_sections
from bot.schemas.stats import PlayerBioDTO, PlayerSeasonStatsDTO
from bot.services.screen_data_status import append_data_status, screen_reads


@pytest.mark.parametrize("value,label", [(9,"Ниже среднего"),(10,"Средний уровень"),(20,"Средний уровень"),(21,"Выше среднего")])
def test_quartile_boundaries(value, label):
    assert metric_band("PTS", value, {"q25":10,"q75":20}) == label


def test_unknown_and_incomplete_distributions():
    assert quartiles(list(range(19))) is None
    assert quartiles([1.0] * 19 + [None]) is None
    assert quartiles(list(range(20))) == (4.75, 14.25)
    assert metric_band("PTS", 15, {}) == ""
    assert metric_band("PTS", float("nan"), {"q25":10,"q75":20}) == ""


def test_role_is_not_quality_and_defense_reverses_direction():
    assert metric_band("USG%", 30, {"q25":15,"q75":25}) == "Высокая нагрузка"
    assert metric_band("Defensive Rating", 90, {"q25":100,"q75":110}) == "Выше среднего"


def bio(status="retired"):
    return PlayerBioDTO(player_id=1,name="Example",photo_url="",nba_status=status,
                        team_name="Нет текущей команды NBA",is_active=False,
                        status_effective_at="2026-06-30")


def test_card_is_clean_and_does_not_retire_free_agents():
    retired = format_bio_summary(bio())
    assert "Завершил карьеру" in retired
    assert "Статус" not in retired
    assert "Завершил карьеру" not in format_bio_summary(bio("free_agent"))


def test_career_known_metrics_survive_unknown_rebounds():
    career = local_career_dto(dict(gp_career=10,pts_career=100,ast_career=20,reb_career=None))
    assert career is not None and career.pts_total == 100 and career.reb_total is None
    text = format_career_view(bio(),career.model_copy(update={"coverage_note":"Technical coverage", "covered_seasons":("1950-51",)}))
    assert "Статистика за всю карьеру" in text
    assert "Technical coverage" not in text and "Охват" not in text


def test_season_interpretation_and_preserved_context():
    season = PlayerSeasonStatsDTO(season="2023-24",gp=60,pts_per_game=25,
        benchmarks={"PTS":{"league":10,"q25":8,"q75":20}})
    sections = season_sections(bio(),season,None,[],"2023-24")
    assert len(sections) == 5 and "Выше среднего" in sections[0]
    assert "Команды и сезоны" in sections[4]
    assert all("2023-24" in text for text in sections)


def test_freshness_uses_original_time_without_diagnostics():
    snapshot = SimpleNamespace(fetched_at=datetime(2026,10,11,22,0,tzinfo=timezone.utc),kind="get_career_stats")
    token = screen_reads.set(((snapshot,True,False,True,"failed",None,"source_http_403"),))
    try:
        text = append_data_status("Карточка")
        assert "12.10.2026 01:00" in text
        assert "403" not in text and "очеред" not in text and "⚠" not in text
    finally:
        screen_reads.reset(token)


def test_efficiency_uses_components_not_rounded_percentages():
    assert derived_observation("TS%", {"points":120.,"field_goal_attempts":80.,"free_throw_attempts":20.}) == pytest.approx(120 / (2 * (80 + .44 * 20)))
    assert derived_observation("TS%", {"points":120.,"field_goal_attempts":80.}) is None
    assert derived_observation("AST/TOV", {"assists":10.,"turnovers":0.}) is None


def test_unknown_completeness_masks_only_that_career_metric():
    from bot.schemas.stats import PlayerCareerStatsDTO
    career = PlayerCareerStatsDTO(gp_total=10,pts_total=100,pts_per_game=10,reb_total=99,reb_per_game=9.9,
        complete_fields=frozenset({"gp_total","pts_total"}))
    text = format_career_view(bio(),career)
    assert "100" in text and "9.9" not in text and "99" not in text


def test_unknown_assists_do_not_hide_known_games_and_points():
    career = local_career_dto(dict(gp_career=10,pts_career=100,ast_career=None,reb_career=None))
    assert career is not None and career.gp_total == 10 and career.pts_total == 100
    assert career.ast_total is None and career.ast_per_game is None
    assert "100" in format_career_view(bio(),career)


def test_missing_player_in_source_cohort_suppresses_quartile_verdicts(tmp_path):
    import sqlite3
    from contextlib import closing
    from bot.database.season_benchmarks import _season

    path = tmp_path / "cohort.sqlite"
    fields = ("games minutes points rebounds assists steals blocks turnovers "
              "offensive_rebounds defensive_rebounds personal_fouls field_goals "
              "field_goal_attempts three_pointers three_point_attempts free_throws "
              "free_throw_attempts").split()
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE candidate_player_season_stats (bref_player_id TEXT, "
                   "season_end_year INTEGER, league TEXT, team_code TEXT, position TEXT, "
                   + ",".join(name + " REAL" for name in fields) + ")")
        db.execute("CREATE TABLE bref_player_season_info (player_id TEXT, season TEXT, lg TEXT)")
        for i in range(21):
            values = dict.fromkeys(fields, 82)
            values.update(minutes=1640, points=(i + 1) * 82)
            db.execute("INSERT INTO candidate_player_season_stats VALUES ("
                       + ",".join("?" for _ in range(5 + len(fields))) + ")",
                       (str(i), 2024, "NBA", "BOS", "C", *values.values()))
            db.execute("INSERT INTO bref_player_season_info VALUES (?,?,?)", (str(i), "2024", "NBA"))
        db.commit()
        _, complete = _season(path.as_uri(), 0, 2024)
        assert complete["league"]["PTS__q25"] == 6
        db.execute("DELETE FROM candidate_player_season_stats WHERE bref_player_id='20'")
        db.commit()
        _, partial = _season(path.as_uri(), 1, 2024)
        assert partial["league"]["PTS"] is not None
        assert "PTS__q25" not in partial["league"]
