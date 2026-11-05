"""Unit tests for player career accolades aggregation and presentation (Sprint 7.2)."""
import pytest
from bot.players.handlers import format_bio_summary, format_player_accolades_block
from bot.schemas.player import PlayerAccoladesDTO
from bot.schemas.stats import PlayerBioDTO
from bot.services.official_analytics_service import OfficialAnalyticsService
from pydantic import ValidationError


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
    assert accolades.all_star_selections >= 14
    assert accolades.all_star_mvp_count == 3
    assert accolades.roty_year == "2003-04"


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
    assert accolades.all_star_selections >= 10
    assert accolades.all_star_mvp_count == 2


def test_michael_jordan_career_accolades():
    """Verify career accolades aggregation for Michael Jordan (ID: 893)."""
    service = OfficialAnalyticsService()
    accolades = service.get_player_career_accolades(893)

    assert accolades.championships == ["1991", "1992", "1993", "1996", "1997", "1998"]
    assert accolades.mvp_count == 5
    assert accolades.finals_mvp_count == 6
    assert accolades.dpoy_count == 1
    assert accolades.roty_year == "1984-85"
    assert accolades.all_nba_1st == 10
    assert accolades.all_nba_2nd == 1
    assert accolades.all_def_1st == 9
    assert accolades.all_star_selections >= 12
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
    assert accolades.all_star_selections >= 7


def test_role_players_and_legends_championship_rings():
    """Verify championship rings aggregation for superstars and role players without hardcode."""
    service = OfficialAnalyticsService()

    # Robert Horry (7 rings with HOU, LAL, SAS)
    horry = service.get_player_career_accolades(109)
    assert horry.championships == ["1994", "1995", "2000", "2001", "2002", "2005", "2007"]

    # Steve Kerr (5 rings with CHI, SAS)
    kerr = service.get_player_career_accolades(70)
    assert kerr.championships == ["1996", "1997", "1998", "1999", "2003"]

    # Derek Fisher (5 rings with LAL)
    fisher = service.get_player_career_accolades(965)
    assert fisher.championships == ["2000", "2001", "2002", "2009", "2010"]

    # Bill Russell (11 rings with BOS)
    russell = service.get_player_career_accolades(78049)
    assert len(russell.championships) == 11
    assert russell.championships == ["1957", "1959", "1960", "1961", "1962", "1963", "1964", "1965", "1966", "1968", "1969"]

    # Kobe Bryant (5 rings)
    kobe = service.get_player_career_accolades(977)
    assert kobe.championships == ["2000", "2001", "2002", "2009", "2010"]

    # Tim Duncan (5 rings)
    duncan = service.get_player_career_accolades(1495)
    assert duncan.championships == ["1999", "2003", "2005", "2007", "2014"]


@pytest.mark.asyncio
async def test_relational_champion_roster_database_integrity():
    """Verify relational database integrity of historical champion rosters."""
    from bot.database.repositories.archive import ArchiveRepository
    from bot.database.repositories.champion_roster_repository import (
        ChampionRosterRepository,
    )
    from bot.database.session import get_session

    async with get_session() as session:
        repo = ChampionRosterRepository(session)
        archive_repo = ArchiveRepository(session)

        # 1. Robert Horry relational lookup
        horry_years = await repo.get_championship_years(109)
        assert horry_years == ["1994", "1995", "2000", "2001", "2002", "2005", "2007"]

        # 2. Steve Kerr relational lookup
        kerr_years = await repo.get_championship_years(70)
        assert kerr_years == ["1996", "1997", "1998", "1999", "2003"]

        # 3. Intersect with season_archives champion_team_id
        for roster in await repo.get_by_player_id(109):
            archive = await archive_repo.get_season(roster.season)
            assert archive is not None
            assert archive.champion_team_id == roster.team_id


def test_unknown_or_zero_awards_player():
    """Verify that a player without accolades preserves unknown fields and empty block."""
    service = OfficialAnalyticsService()
    accolades = service.get_player_career_accolades(99999999)

    assert accolades.championships == []
    assert accolades.mvp_count is None
    assert accolades.finals_mvp_count is None
    assert accolades.dpoy_count is None
    assert accolades.roty_year is None
    assert accolades.sixth_man_count is None
    assert accolades.mip_year is None
    assert accolades.clutch_poy_count is None
    assert accolades.all_nba_1st is None
    assert accolades.all_nba_2nd is None
    assert accolades.all_nba_3rd is None
    assert accolades.all_def_1st is None
    assert accolades.all_def_2nd is None
    assert accolades.all_rookie_1st is None
    assert accolades.all_star_appearances is None
    assert accolades.all_star_mvp_count is None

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
    text_lbj = format_bio_summary(bio=bio_lbj, accolades=OfficialAnalyticsService.get_player_career_accolades(bio_lbj.player_id))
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
