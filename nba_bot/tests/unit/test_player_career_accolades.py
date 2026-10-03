"""Unit tests for player career accolades aggregation and presentation (Sprint 7.2)."""
import pytest
from pydantic import ValidationError

from bot.handlers.player import format_bio_summary, format_player_accolades_block
from bot.schemas.player import PlayerAccoladesDTO
from bot.schemas.stats import PlayerBioDTO
from bot.services.official_analytics_service import OfficialAnalyticsService


def test_player_accolades_dto_immutability():
    """Verify PlayerAccoladesDTO is frozen and immutable."""
    dto = PlayerAccoladesDTO(
        championships=["2012", "2013", "2016", "2020"],
        mvp_count=4,
        finals_mvp_count=4,
        all_nba_1st=13,
        all_nba_2nd=4,
        all_nba_3rd=4,
        all_def_1st=5,
        all_def_2nd=1,
        all_rookie_1st=True,
        all_star_appearances=21,
        all_star_mvp_count=3,
        roty_year="2004",
    )
    assert len(dto.championships) == 4
    assert dto.mvp_count == 4

    with pytest.raises(ValidationError):
        dto.mvp_count = 5  # type: ignore


def test_lebron_james_career_accolades():
    """Verify career accolades aggregation for LeBron James (ID: 2544)."""
    service = OfficialAnalyticsService()
    accolades = service.get_player_career_accolades(2544)

    assert accolades.championships == ["2012", "2013", "2016", "2020"]
    assert accolades.mvp_count == 4
    assert accolades.finals_mvp_count == 4
    assert accolades.all_nba_1st == 13
    assert accolades.all_nba_2nd == 4
    assert accolades.all_nba_3rd == 4
    assert accolades.all_def_1st == 5
    assert accolades.all_def_2nd == 1
    assert accolades.all_rookie_1st is True
    assert accolades.all_star_appearances >= 14
    assert accolades.all_star_mvp_count == 3
    assert accolades.roty_year == "2004"


def test_stephen_curry_career_accolades():
    """Verify career accolades aggregation for Stephen Curry (ID: 201939)."""
    service = OfficialAnalyticsService()
    accolades = service.get_player_career_accolades(201939)

    assert accolades.championships == ["2015", "2017", "2018", "2022"]
    assert accolades.mvp_count == 2
    assert accolades.finals_mvp_count == 1
    assert accolades.all_nba_1st == 4
    assert accolades.all_nba_2nd == 5
    assert accolades.all_nba_3rd == 2
    assert accolades.clutch_poy_count == 1
    assert accolades.all_star_appearances >= 10
    assert accolades.all_star_mvp_count == 2


def test_michael_jordan_career_accolades():
    """Verify career accolades aggregation for Michael Jordan (ID: 893)."""
    service = OfficialAnalyticsService()
    accolades = service.get_player_career_accolades(893)

    assert accolades.championships == ["1991", "1992", "1993", "1996", "1997", "1998"]
    assert accolades.mvp_count == 5
    assert accolades.finals_mvp_count == 6
    assert accolades.dpoy_count == 1
    assert accolades.roty_year == "1985"
    assert accolades.all_nba_1st == 10
    assert accolades.all_nba_2nd == 1
    assert accolades.all_def_1st == 8
    assert accolades.all_star_appearances >= 12
    assert accolades.all_star_mvp_count == 3


def test_nikola_jokic_career_accolades():
    """Verify career accolades aggregation for Nikola Jokic (ID: 203999)."""
    service = OfficialAnalyticsService()
    accolades = service.get_player_career_accolades(203999)

    assert accolades.championships == ["2023"]
    assert accolades.mvp_count == 3
    assert accolades.finals_mvp_count == 1
    assert accolades.all_nba_1st == 6
    assert accolades.all_nba_2nd == 2
    assert accolades.all_star_appearances >= 7


def test_unknown_or_zero_awards_player():
    """Verify that a player without accolades returns all zero fields and empty block."""
    service = OfficialAnalyticsService()
    accolades = service.get_player_career_accolades(99999999)

    assert accolades.championships == []
    assert accolades.mvp_count == 0
    assert accolades.finals_mvp_count == 0
    assert accolades.dpoy_count == 0
    assert accolades.roty_year is None
    assert accolades.sixth_man_count == 0
    assert accolades.mip_year is None
    assert accolades.clutch_poy_count == 0
    assert accolades.all_nba_1st == 0
    assert accolades.all_nba_2nd == 0
    assert accolades.all_nba_3rd == 0
    assert accolades.all_def_1st == 0
    assert accolades.all_def_2nd == 0
    assert accolades.all_rookie_1st is False
    assert accolades.all_star_appearances == 0
    assert accolades.all_star_mvp_count == 0

    block = format_player_accolades_block(accolades)
    assert block == []


def test_format_player_accolades_block_formatting():
    """Verify formatting of the accolades block into telegram-ready HTML strings."""
    accolades = PlayerAccoladesDTO(
        championships=["2012", "2013", "2016", "2020"],
        mvp_count=4,
        finals_mvp_count=4,
        all_nba_1st=13,
        all_nba_2nd=4,
        all_nba_3rd=4,
        all_def_1st=5,
        all_def_2nd=1,
        all_rookie_1st=True,
        all_star_appearances=21,
        all_star_mvp_count=3,
        roty_year="2004",
    )
    block = format_player_accolades_block(accolades)
    full_text = "\n".join(block)

    assert "🏆 <b>Карьерные достижения:</b>" in full_text
    assert "• 4× Чемпион NBA (2012, 2013, 2016, 2020)" in full_text
    assert "4× MVP лиги │ 4× MVP Финала" in full_text
    assert "21× All-NBA (13× 1st, 4× 2nd, 4× 3rd)" in full_text
    assert "6× All-Defensive (5× 1st, 1× 2nd)" in full_text
    assert "21× All-Star (3× MVP) │ ROTY (2004)" in full_text


def test_format_bio_summary_with_and_without_accolades():
    """Verify that player bio card text displays accolades when present and hides when absent."""
    bio_lbj = PlayerBioDTO(
        player_id=2544,
        name="LeBron James",
        photo_url="https://example.com/lbj.png",
        is_active=True,
        position="F",
        jersey_number="23",
        team_name="Los Angeles Lakers",
        height="206 см",
        weight="113 кг",
        draft="2003, Round 1, Pick 1",
    )
    text_lbj = format_bio_summary(bio=bio_lbj)
    assert "🏆 <b>Карьерные достижения:</b>" in text_lbj
    assert "4× Чемпион NBA" in text_lbj
    assert "4× MVP лиги" in text_lbj

    bio_unknown = PlayerBioDTO(
        player_id=99999999,
        name="John Unknown",
        photo_url="https://example.com/unknown.png",
        is_active=True,
    )
    text_unknown = format_bio_summary(bio=bio_unknown)
    assert "🏆 <b>Карьерные достижения:</b>" not in text_unknown
    assert "Чемпион NBA" not in text_unknown
