"""Unit tests strictly verifying 2023-24 historical awards rectification and 2024-25 purity."""
import pytest
from bot.analytics.rules.awards_history import get_season_awards, AWARDS_HISTORICAL_REGISTRY
from tests.fixtures.seed_archive_data import HISTORICAL_SEASONS


def test_awards_2023_24_defense_rookie_sixth_mip_clutch_strictly_rectified():
    """Verify Rudy Gobert DPOY, Victor Wembanyama ROTY, Naz Reid 6MOY, Tyrese Maxey MIP, Stephen Curry Clutch POY."""
    awards = get_season_awards("2023-24")
    assert awards is not None

    # Strict ground-truth assertions
    assert awards.dpoy == "Rudy Gobert", "DPOY must be Rudy Gobert (not Wembanyama)"
    assert awards.roty == "Victor Wembanyama", "ROTY must be Victor Wembanyama (not Castle)"
    assert awards.sixth_man == "Naz Reid", "6MOY must be Naz Reid (not Monk)"
    assert awards.mip == "Tyrese Maxey", "MIP must be Tyrese Maxey (not Daniels)"
    assert awards.clutch_poy == "Stephen Curry", "Clutch POY must be Stephen Curry (not Gilgeous-Alexander)"


def test_awards_2023_24_mvp_fmvp_coty_and_champions():
    """Verify Nikola Jokic MVP, Jaylen Brown Finals MVP, Mark Daigneault COTY, and Celtics 4-1 Dallas."""
    awards = get_season_awards("2023-24")
    assert awards is not None

    assert awards.mvp == "Nikola Jokić"
    assert awards.finals_mvp == "Jaylen Brown"
    assert awards.coty == "Mark Daigneault"

    # Seed verification
    seed_23 = next((s for s in HISTORICAL_SEASONS if s["season_id"] == "2023-24"), None)
    assert seed_23 is not None
    assert seed_23["champion_name"] == "Boston Celtics"
    assert seed_23["runner_up_name"] == "Dallas Mavericks"
    assert seed_23["finals_score"] == "4-1"


def test_awards_2023_24_scoring_leader_doncic():
    """Verify Luka Doncic (33.9 PPG) is strictly scoring leader for 2023-24."""
    awards = get_season_awards("2023-24")
    assert awards is not None
    assert awards.scoring_leader == "Luka Dončić"
    assert awards.scoring_ppg == pytest.approx(33.9)

    seed_23 = next((s for s in HISTORICAL_SEASONS if s["season_id"] == "2023-24"), None)
    assert seed_23 is not None
    assert "Luka" in seed_23["scoring_leader"] and "33.9 PPG" in seed_23["scoring_leader"]


def test_awards_2024_25_canonical_and_2026_27_none():
    """Verify season 2024-25 has authentic canonical awards and 2026-27 is None."""
    awards_24 = get_season_awards("2024-25")
    assert awards_24 is not None
    assert awards_24.mvp == "Shai Gilgeous-Alexander"
    assert awards_24.finals_mvp == "Shai Gilgeous-Alexander"
    assert awards_24.roty == "Stephon Castle"
    assert get_season_awards("2026-27") is None
