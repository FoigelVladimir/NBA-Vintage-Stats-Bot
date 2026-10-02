"""Unit tests for Historical Awards Registry and era-aware awards display."""
import pytest
from pydantic import ValidationError

from bot.analytics.rules.awards_history import (
    AWARDS_HISTORICAL_REGISTRY,
    get_season_awards,
)
from bot.handlers.archive import format_season_card_text
from bot.schemas.archive import SeasonAwardsDTO


def test_season_awards_dto_immutability():
    """Verify SeasonAwardsDTO is frozen and immutable."""
    dto = SeasonAwardsDTO(
        season="1995-96",
        mvp="Michael Jordan",
        finals_mvp="Michael Jordan",
        dpoy="Gary Payton",
        roty="Damon Stoudamire",
        sixth_man="Toni Kukoc",
        mip="Gheorghe Muresan",
        clutch_poy=None,
        scoring_leader="Michael Jordan (30.4)",
    )
    with pytest.raises(ValidationError):
        dto.mvp = "Karl Malone"


def test_era_awards_1948_49_only_scoring_leader():
    """Verify 1948-49 has strictly Scoring Leader and no unestablished awards."""
    awards = get_season_awards("1948-49")
    assert awards is not None
    assert awards.season == "1948-49"
    assert awards.scoring_leader == "George Mikan (28.3)"
    assert awards.mvp is None
    assert awards.finals_mvp is None
    assert awards.dpoy is None
    assert awards.roty is None
    assert awards.sixth_man is None
    assert awards.mip is None
    assert awards.clutch_poy is None


def test_era_awards_1960_61_mvp_roty_scoring():
    """Verify 1960-61 has MVP, ROTY, Scoring Leader but no Finals MVP, DPOY, 6MOY, MIP."""
    awards = get_season_awards("1960-61")
    assert awards is not None
    assert awards.mvp == "Bill Russell"
    assert awards.roty == "Oscar Robertson"
    assert awards.scoring_leader == "Wilt Chamberlain (38.4)"
    assert awards.finals_mvp is None
    assert awards.dpoy is None
    assert awards.sixth_man is None
    assert awards.mip is None
    assert awards.clutch_poy is None


def test_era_awards_1975_76_mvp_finals_mvp_roty_scoring():
    """Verify 1975-76 has MVP, Finals MVP, ROTY, Scoring Leader but no DPOY."""
    awards = get_season_awards("1975-76")
    assert awards is not None
    assert awards.mvp == "Kareem Abdul-Jabbar"
    assert awards.finals_mvp == "Jo Jo White"
    assert awards.roty == "Alvan Adams"
    assert awards.scoring_leader == "Bob McAdoo (31.1)"
    assert awards.dpoy is None
    assert awards.sixth_man is None
    assert awards.mip is None
    assert awards.clutch_poy is None


def test_era_awards_1995_96_full_90s_awards():
    """Verify 1995-96 contains all established modern awards except Clutch POY."""
    awards = get_season_awards("1995-96")
    assert awards is not None
    assert awards.mvp == "Michael Jordan"
    assert awards.finals_mvp == "Michael Jordan"
    assert awards.dpoy == "Gary Payton"
    assert awards.roty == "Damon Stoudamire"
    assert awards.sixth_man == "Toni Kukoc"
    assert awards.mip == "Gheorghe Muresan"
    assert awards.scoring_leader == "Michael Jordan (30.4)"
    assert awards.clutch_poy is None


def test_era_awards_2022_23_and_modern_includes_clutch_poy():
    """Verify 2022-23 and newer seasons include the modern Clutch Player of the Year award."""
    awards_22_23 = get_season_awards("2022-23")
    assert awards_22_23 is not None
    assert awards_22_23.clutch_poy == "De'Aaron Fox"
    assert awards_22_23.mvp == "Joel Embiid"
    assert awards_22_23.finals_mvp == "Nikola Jokic"

    awards_23_24 = get_season_awards("2023-24")
    assert awards_23_24 is not None
    assert awards_23_24.clutch_poy == "Stephen Curry"
    assert awards_23_24.mvp == "Nikola Jokic"
    assert awards_23_24.roty == "Victor Wembanyama"


def test_format_season_card_text_era_filtering():
    """Verify format_season_card_text omits unestablished awards lines."""
    # 1948-49: only scoring leader should appear in awards section
    text_48 = format_season_card_text(
        season_id="1948-49",
        champion_name="Minneapolis Lakers",
        runner_up_name="Washington Capitols",
        finals_score="4-2",
    )
    assert "ИТОГИ СЕЗОНА NBA 1948-49" in text_48
    assert "Minneapolis Lakers" in text_48
    assert "Лидер по очкам:" in text_48
    assert "George Mikan" in text_48
    assert "MVP:" not in text_48
    assert "MVP Финала:" not in text_48
    assert "DPOY:" not in text_48
    assert "ROTY:" not in text_48
    assert "6th Man:" not in text_48

    # 1960-61: MVP, ROTY, Scoring Leader should appear, but not Finals MVP or DPOY
    text_60 = format_season_card_text(
        season_id="1960-61",
        champion_name="Boston Celtics",
        runner_up_name="St. Louis Hawks",
        finals_score="4-1",
    )
    assert "Bill Russell" in text_60
    assert "Oscar Robertson" in text_60
    assert "Wilt Chamberlain" in text_60
    assert "MVP Финала:" not in text_60
    assert "DPOY:" not in text_60

    # 1995-96: full set appears
    text_95 = format_season_card_text(
        season_id="1995-96",
        champion_name="Chicago Bulls",
        runner_up_name="Seattle SuperSonics",
        finals_score="4-2",
    )
    assert "Michael Jordan" in text_95
    assert "Gary Payton" in text_95
    assert "Damon Stoudamire" in text_95
    assert "Toni Kukoc" in text_95
    assert "Gheorghe Muresan" in text_95
    assert "Clutch POY:" not in text_95


def test_get_season_awards_2026_27_and_future_returns_none():
    """Verify active and future seasons return None from awards registry."""
    assert get_season_awards("2026-27") is None
    assert get_season_awards("2027-28") is None
    assert get_season_awards("invalid-season") is None
    # 2024-25 and 2025-26 are now completed
    assert get_season_awards("2024-25") is not None
    assert get_season_awards("2025-26") is not None


def test_season_awards_2023_24_full_ground_truth():
    """Verify authentic historical 2023-24 awards with 0% synthetic data."""
    awards = get_season_awards("2023-24")
    assert awards is not None
    assert awards.mvp == "Nikola Jokic"
    assert awards.finals_mvp == "Jaylen Brown"
    assert awards.dpoy == "Rudy Gobert"
    assert awards.roty == "Victor Wembanyama"
    assert awards.sixth_man == "Naz Reid"
    assert awards.mip == "Tyrese Maxey"
    assert awards.clutch_poy == "Stephen Curry"
    assert "Luka Doncic" in (awards.scoring_leader or "")
    assert awards.coty == "Mark Daigneault"


def test_season_awards_2024_25_and_2025_26_completed():
    """Verify 2024-25 and 2025-26 awards are officially recorded."""
    awards_24 = get_season_awards("2024-25")
    assert awards_24 is not None
    assert awards_24.mvp == "Shai Gilgeous-Alexander"
    assert awards_24.finals_mvp == "Shai Gilgeous-Alexander"
    assert awards_24.dpoy == "Evan Mobley"
    assert awards_24.roty == "Stephon Castle"

    awards_25 = get_season_awards("2025-26")
    assert awards_25 is not None
    assert awards_25.mvp == "Shai Gilgeous-Alexander"
    assert awards_25.finals_mvp == "Shai Gilgeous-Alexander"
    assert awards_25.dpoy == "Victor Wembanyama"
    assert awards_25.roty == "Cooper Flagg"


def test_coty_historical_era_guard_pre_1962():
    """Verify Coach of the Year is None for all seasons prior to 1962-63."""
    for season in ["1946-47", "1948-49", "1954-55", "1960-61", "1961-62"]:
        awards = get_season_awards(season)
        assert awards is not None, f"Season {season} should exist in registry"
        assert awards.coty is None, f"COTY must be None for pre-1962 season {season}"


def test_coty_first_inaugural_winner_1962_63():
    """Verify inaugural Coach of the Year in 1962-63 is Harry Gallatin."""
    awards = get_season_awards("1962-63")
    assert awards is not None
    assert awards.coty == "Harry Gallatin"


def test_coty_legendary_coaches_presence():
    """Verify iconic NBA coaches are properly recorded in COTY registry."""
    auerbach = get_season_awards("1964-65")
    assert auerbach is not None and auerbach.coty == "Red Auerbach"

    riley_90 = get_season_awards("1989-90")
    assert riley_90 is not None and riley_90.coty == "Pat Riley"

    jackson_96 = get_season_awards("1995-96")
    assert jackson_96 is not None and jackson_96.coty == "Phil Jackson"

    pop_03 = get_season_awards("2002-03")
    assert pop_03 is not None and pop_03.coty == "Gregg Popovich"

    kerr_16 = get_season_awards("2015-16")
    assert kerr_16 is not None and kerr_16.coty == "Steve Kerr"

    brown_23 = get_season_awards("2022-23")
    assert brown_23 is not None and brown_23.coty == "Mike Brown"

    daigneault_24 = get_season_awards("2023-24")
    assert daigneault_24 is not None and daigneault_24.coty == "Mark Daigneault"


def test_format_season_card_text_coty_display():
    """Verify format_season_card_text formats COTY when present and omits when None."""
    # 1995-96 with Phil Jackson
    text_96 = format_season_card_text(
        season_id="1995-96",
        champion_name="Chicago Bulls",
        runner_up_name="Seattle SuperSonics",
        finals_score="4-2",
    )
    assert "👔 <b>Тренер года:</b> Phil Jackson" in text_96

    # 1960-61 pre-COTY era
    text_61 = format_season_card_text(
        season_id="1960-61",
        champion_name="Boston Celtics",
        runner_up_name="St. Louis Hawks",
        finals_score="4-1",
    )
    assert "Тренер года:" not in text_61

