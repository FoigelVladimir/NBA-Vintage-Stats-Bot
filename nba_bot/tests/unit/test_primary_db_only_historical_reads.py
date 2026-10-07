from bot.analytics.rules.all_defensive_history import get_all_defensive_team
from bot.analytics.rules.all_nba_history import get_historical_all_nba_roster
from bot.analytics.rules.all_rookie_history import get_all_rookie_team
from bot.analytics.rules.all_star_history import get_all_star_history_record
from bot.analytics.rules.awards_history import get_season_awards
from bot.analytics.rules.draft_history import get_historical_draft
from bot.analytics.rules.playoffs_history import build_playoffs_summary
from bot.analytics.rules.standings_history import get_historical_standings
from bot.analytics.rules.team_ratings_history import calculate_historical_team_ratings
from bot.database.session import get_database_file_path


def test_application_database_is_the_new_primary_file():
    path = get_database_file_path()
    assert path is not None
    assert path.name == "nba_bot_primary.sqlite"
    assert path.is_file()


def test_uncovered_historical_screens_do_not_fall_back_to_code_or_json(tmp_path,monkeypatch):
    # Empty isolated DB: legacy registries must never fill missing facts.
    import sqlite3
    from types import SimpleNamespace
    from sqlalchemy.engine import make_url
    import bot.database.session as application
    path=tmp_path/'empty.sqlite'
    sqlite3.connect(path).close()
    monkeypatch.setattr(application,'engine',SimpleNamespace(url=make_url('sqlite+aiosqlite:///'+path.as_posix())))
    assert get_historical_standings("1995-96") is None
    assert get_season_awards("1995-96") is None
    assert get_historical_all_nba_roster("1995-96") == []
    assert get_all_defensive_team("1995-96") is None
    assert get_all_rookie_team("1995-96") is None
    assert get_all_star_history_record("1995-96") is None
    assert get_historical_draft("1900") is None
    assert build_playoffs_summary("1900-01").series == []
    assert calculate_historical_team_ratings("1900-01") == []
