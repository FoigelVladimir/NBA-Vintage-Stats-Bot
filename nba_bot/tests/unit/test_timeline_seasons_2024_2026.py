"""Unit tests for Canonical Ingestion of Seasons 2024-25 and 2025-26.

Verifies:
- 2024-25 champion Oklahoma City Thunder 4-3 Indiana Pacers and official awards.
- 2025-26 champion New York Knicks 4-1 San Antonio Spurs and official awards.
- Full 15-series playoff brackets for both 2024-25 and 2025-26.
- Full All-Star Games 2025 and 2026 with authentic rosters and injury replacements.
- Complete isolation of unfinalized season 2026-27 (TBD status only).
"""
import pytest

from bot.analytics.rules.all_defensive_history import (
    get_all_defensive_team,
)
from bot.analytics.rules.all_nba_history import (
    get_historical_all_nba_roster,
)
from bot.analytics.rules.all_rookie_history import (
    get_all_rookie_team,
)
from bot.analytics.rules.all_star_history import (
    ASG_PLAYED,
    ASG_UPCOMING,
    get_all_star_history_record,
    get_all_star_summary,
)
from bot.analytics.rules.awards_history import (
    get_season_awards,
)
from bot.analytics.rules.playoffs_history import (
    CURATED_PLAYOFFS_SERIES,
    build_playoffs_summary,
)
from tests.fixtures.seed_archive_data import HISTORICAL_SEASONS
from bot.handlers.archive import format_season_card_text
from bot.keyboards.archive import get_season_card_kb


def test_seasons_2024_25_and_2025_26_champions_in_seed_data():
    """Verify champions and finalists in HISTORICAL_SEASONS match canonical dataset."""
    seasons_by_id = {s["season_id"]: s for s in HISTORICAL_SEASONS}

    # 2024-25: Oklahoma City Thunder 4-3 Indiana Pacers
    assert "2024-25" in seasons_by_id
    s_24 = seasons_by_id["2024-25"]
    assert s_24["champion_name"] == "Oklahoma City Thunder"
    assert s_24["champion_team_id"] == 1610612760
    assert s_24["runner_up_name"] == "Indiana Pacers"
    assert s_24["finals_score"] == "4-3"
    assert s_24["finals_mvp"] == "Shai Gilgeous-Alexander"
    assert s_24["season_mvp"] == "Shai Gilgeous-Alexander"
    assert "32.7 PPG" in s_24["scoring_leader"]

    # 2025-26: New York Knicks 4-1 San Antonio Spurs
    assert "2025-26" in seasons_by_id
    s_25 = seasons_by_id["2025-26"]
    assert s_25["champion_name"] == "New York Knicks"
    assert s_25["champion_team_id"] == 1610612752
    assert s_25["runner_up_name"] == "San Antonio Spurs"
    assert s_25["finals_score"] == "4-1"
    assert s_25["finals_mvp"] == "Jalen Brunson"
    assert s_25["season_mvp"] == "Shai Gilgeous-Alexander"
    assert "33.5 PPG" in s_25["scoring_leader"]

    # 2026-27: Strict isolation (TBD)
    assert "2026-27" in seasons_by_id
    s_26 = seasons_by_id["2026-27"]
    assert s_26["champion_name"] == "TBD / In-Progress"
    assert s_26["runner_up_name"] == "TBD"
    assert s_26["finals_score"] == "TBD"
    assert s_26["champion_team_id"] is None


def test_season_awards_2024_25_canonical():
    """Verify 2024-25 individual awards: SGA, Mobley, Castle, Pritchard, Daniels, Brunson, Atkinson."""
    awards = get_season_awards("2024-25")
    assert awards is not None
    assert awards.mvp == "Shai Gilgeous-Alexander"
    assert awards.finals_mvp == "Shai Gilgeous-Alexander"
    assert awards.dpoy == "Evan Mobley"
    assert awards.roty == "Stephon Castle"
    assert awards.sixth_man == "Payton Pritchard"
    assert awards.mip == "Dyson Daniels"
    assert awards.clutch_poy == "Jalen Brunson"
    assert awards.coty == "Kenny Atkinson"
    assert awards.scoring_leader == 'Shai Gilgeous-Alexander'
    assert awards.scoring_ppg == 32.7


def test_season_awards_2025_26_canonical():
    """Verify 2025-26 individual awards: SGA, Brunson, Wembanyama, Flagg, Keldon Johnson, NAW, Mazzulla, Doncic."""
    awards = get_season_awards("2025-26")
    assert awards is not None
    assert awards.mvp == "Shai Gilgeous-Alexander"
    assert awards.finals_mvp == "Jalen Brunson"
    assert awards.dpoy == "Victor Wembanyama"
    assert awards.roty == "Cooper Flagg"
    assert awards.sixth_man == "Keldon Johnson"
    assert awards.mip == "Nickeil Alexander-Walker"
    assert awards.clutch_poy == "Shai Gilgeous-Alexander"
    assert awards.coty == "Joe Mazzulla"
    assert awards.scoring_leader == 'Luka Dončić'
    assert awards.scoring_ppg == 33.5


def test_season_awards_2026_27_isolated_none():
    """Verify 2026-27 awards are strictly None."""
    assert get_season_awards("2026-27") is None


def test_seasons_2024_25_and_2025_26_all_nba_teams():
    """Verify All-NBA rosters for 2024-25 and 2025-26 (3 teams, 5 players each)."""
    teams_24 = get_historical_all_nba_roster("2024-25")
    assert len(teams_24) == 3
    for t in teams_24:
        assert len(t.players) == 5
    t24_1st = [p.full_name for p in teams_24[0].players]
    assert "Shai Gilgeous-Alexander" in t24_1st
    assert "Nikola Jokić" in t24_1st
    assert "Jayson Tatum" in t24_1st

    teams_25 = get_historical_all_nba_roster("2025-26")
    assert len(teams_25) == 3
    for t in teams_25:
        assert len(t.players) == 5
    t25_1st = [p.full_name for p in teams_25[0].players]
    assert "Luka Dončić" in t25_1st
    assert "Victor Wembanyama" in t25_1st

    # 2026-27 has no All-NBA
    assert len(get_historical_all_nba_roster("2026-27")) == 0


def test_seasons_2024_25_and_2025_26_all_defensive_teams():
    """Verify All-Defensive rosters for 2024-25 and 2025-26 (1st and 2nd teams)."""
    def_24 = get_all_defensive_team("2024-25")
    assert def_24 is not None
    assert len(def_24.first_team) == 5
    assert len(def_24.second_team) == 5
    d24_1st = [p.full_name for p in def_24.first_team]
    assert "Dyson Daniels" in d24_1st
    assert "Evan Mobley" in d24_1st

    def_25 = get_all_defensive_team("2025-26")
    assert def_25 is not None
    assert len(def_25.first_team) == 5
    assert len(def_25.second_team) == 5
    d25_1st = [p.full_name for p in def_25.first_team]
    assert "Victor Wembanyama" in d25_1st
    assert "Chet Holmgren" in d25_1st

    # 2026-27 is None
    assert get_all_defensive_team("2026-27") is None


def test_seasons_2024_25_and_2025_26_all_rookie_teams():
    """Verify All-Rookie 1st teams for 2024-25 (Castle, Edey, Sarr, Risacher, Wells) and 2025-26 (Flagg, etc.)."""
    rook_24 = get_all_rookie_team("2024-25")
    assert rook_24 is not None
    assert len(rook_24.players) == 5
    r24_names = [p.full_name for p in rook_24.players]
    assert "Stephon Castle" in r24_names
    assert "Zach Edey" in r24_names
    assert "Jaylen Wells" in r24_names

    rook_25 = get_all_rookie_team("2025-26")
    assert rook_25 is not None
    assert len(rook_25.players) == 5
    r25_names = [p.full_name for p in rook_25.players]
    assert "Cooper Flagg" in r25_names
    assert "Kon Knueppel" in r25_names
    assert "Dylan Harper" in r25_names

    # 2026-27 is None
    assert get_all_rookie_team("2026-27") is None


def test_seasons_2024_25_and_2025_26_playoffs_full_15_series():
    """Verify full 15-series playoff bracket for 2024-25 and 2025-26."""
    po_24 = build_playoffs_summary("2024-25", "Oklahoma City Thunder", "Indiana Pacers", "4-3")
    assert len(po_24.series) == 15
    finals_24 = next(s for s in po_24.series if s.round_name == "NBA Finals")
    assert finals_24.winner == "OKC"
    assert finals_24.score == "4-3"

    po_25 = build_playoffs_summary("2025-26", "New York Knicks", "San Antonio Spurs", "4-1")
    assert len(po_25.series) == 15
    finals_25 = next(s for s in po_25.series if s.round_name == "NBA Finals")
    assert finals_25.winner == "NYK"
    assert finals_25.score == "4-1"

    # 2026-27: Empty series
    po_26 = build_playoffs_summary("2026-27", "TBD", "TBD", "TBD")
    assert len(po_26.series) == 0


def test_seasons_2024_25_and_2025_26_all_star_game_protocols():
    """Verify ASG 2025 (Curry MVP, 41-25) and ASG 2026 (Edwards MVP, 47-21) with full 3-team rosters and tournament brackets."""
    from bot.keyboards.archive import get_all_star_kb

    # 2025 (2024-25): 3 Teams (Team Shaq, Team Chuck, Team Kenny)
    asg_25 = get_all_star_summary("2024-25")
    assert asg_25.status == ASG_PLAYED
    assert asg_25.mvp_name == "Stephen Curry"
    assert asg_25.team_1_score == 41
    assert asg_25.team_2_score == 25
    assert asg_25.rosters is not None
    assert len(asg_25.rosters) == 3
    assert "Team Shaq" in asg_25.rosters
    assert "Team Chuck" in asg_25.rosters
    assert "Team Kenny" in asg_25.rosters
    assert asg_25.tournament_bracket is not None
    assert "Final: OGs 41–25 Global Stars" in asg_25.tournament_bracket
    assert asg_25.contest_winners is None  # No accepted contest source in this archive.

    # Verify kb generates buttons for all 3 teams
    kb_25 = get_all_star_kb("2024-25", "2020s", asg_25)
    kb_25_texts = [btn.text for row in kb_25.inline_keyboard for btn in row]
    assert any("Stephen Curry" in t for t in kb_25_texts)
    assert any("Anthony Edwards" in t or "Nikola Jokic" in t for t in kb_25_texts)
    assert any("Donovan Mitchell" in t for t in kb_25_texts)

    # 2026 (2025-26): 3 Teams (USA Stars, USA Stripes, Team World)
    asg_26 = get_all_star_summary("2025-26")
    assert asg_26.status == ASG_PLAYED
    assert asg_26.mvp_name == "Anthony Edwards"
    assert (asg_26.team_1_name, asg_26.team_1_score) == ('Stripes', 21)
    assert (asg_26.team_2_name, asg_26.team_2_score) == ('Stars', 47)
    assert asg_26.rosters is not None
    assert len(asg_26.rosters) == 3
    assert "Team Stars" in asg_26.rosters
    assert "Team Stripes" in asg_26.rosters
    assert "Team World" in asg_26.rosters
    assert asg_26.tournament_bracket is not None
    assert "All-Star Championship: Stripes 21–47 Stars" in asg_26.tournament_bracket

    kb_26 = get_all_star_kb("2025-26", "2020s", asg_26)
    kb_26_texts = [btn.text for row in kb_26.inline_keyboard for btn in row]
    assert any("Anthony Edwards" in t for t in kb_26_texts)
    assert any("Luka Doncic" in t or "Giannis Antetokounmpo" in t for t in kb_26_texts)

    # 2027 (2026-27): ASG_UPCOMING
    rec_27 = get_all_star_history_record("2026-27")
    assert rec_27.status == ASG_UPCOMING


def test_season_cards_text_and_isolation_2026_27():
    """Verify season card text for 2024-25, 2025-26, and 2026-27 preseason isolation."""
    text_24 = format_season_card_text(
        season_id="2024-25",
        champion_name="Oklahoma City Thunder",
        runner_up_name="Indiana Pacers",
        finals_score="4-3",
    )
    assert "Oklahoma City Thunder" in text_24
    assert "Indiana Pacers" in text_24
    assert "Shai Gilgeous-Alexander" in text_24
    assert "синхронизируются" not in text_24

    text_25 = format_season_card_text(
        season_id="2025-26",
        champion_name="New York Knicks",
        runner_up_name="San Antonio Spurs",
        finals_score="4-1",
    )
    assert "New York Knicks" in text_25
    assert "San Antonio Spurs" in text_25
    assert "синхронизируются" not in text_25

    # 2026-27 Banner and keyboard
    text_26 = format_season_card_text(
        season_id="2026-27",
        champion_name="TBD / In-Progress",
        runner_up_name="TBD",
        finals_score="TBD",
    )
    assert "🏀 Сезон NBA 2026-27 находится в процессе (предсезонка)" in text_26
    assert "синхронизируются" not in text_26

    kb_26 = get_season_card_kb("2026-27", "2020s")
    flat_26 = [btn.text for row in kb_26.inline_keyboard for btn in row]
    assert not any("All-NBA" in t for t in flat_26)
    assert not any("All-Defensive" in t for t in flat_26)
    assert not any("All-Rookie" in t for t in flat_26)
    assert not any("Сетка плей-офф" in t for t in flat_26)
    assert any("Таблица регулярки" in t for t in flat_26)
    assert any("All-Star Game" in t for t in flat_26)

    # 2024-25 keyboard has all 6 buttons active
    kb_24 = get_season_card_kb(
        "2024-25", "2020s",
        champ_team_id=1610612760, champ_name="Oklahoma City Thunder",
        runner_up_team_id=1610612754, runner_up_name="Indiana Pacers",
    )
    flat_24 = [btn.text for row in kb_24.inline_keyboard for btn in row]
    assert any("All-NBA" in t for t in flat_24)
    assert any("All-Defensive" in t for t in flat_24)
    assert any("All-Rookie" in t for t in flat_24)
    assert any("Сетка плей-офф" in t for t in flat_24)
    assert any("Таблица регулярки" in t for t in flat_24)
    assert any("All-Star Game" in t for t in flat_24)
    assert any("Состав чемпионов" in t for t in flat_24)
    assert any("Состав финалистов" in t for t in flat_24)
