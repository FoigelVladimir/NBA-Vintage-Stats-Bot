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


def test_get_season_awards_2025_26_and_future_returns_none():
    """Verify active and future seasons return None from awards registry."""
    assert get_season_awards("2025-26") is None
    assert get_season_awards("2026-27") is None
    assert get_season_awards("invalid-season") is None
