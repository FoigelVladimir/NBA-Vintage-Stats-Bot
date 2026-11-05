"""End-to-End (E2E) tests for Real-World Ground-Truth Verification.

Validates:
1. Team standings benchmarks (2015-16 GSW 73-9 89.0%, 1995-96 CHI 72-10 87.8%, 2011-12 CHA 7-59 10.6%).
2. Historical All-Star Games box scores (1998 East 135-114 West Jordan MVP, 2020 Team LeBron 157-155 Kawhi MVP,
   2024 East 211-186 West Lillard MVP) with strict offline isolation.
3. Interactive user flow: ASG summary -> click participant -> drill-down player card -> contextual return.
"""
import pytest
from unittest.mock import AsyncMock

from bot.archive.handlers import (
    callback_all_star,
    set_archive_stats_provider,
)
from bot.players.handlers import handle_player_nav_callback, set_stats_provider
from bot.archive.keyboards import ArchiveNavCallback
from bot.players.keyboards import PlayerNavCallback
from bot.presentation.grid_formatter import (
    format_pct_val,
    format_standings_grid,
    format_standings_table,
)
from bot.schemas.archive import (
    AllStarGameSummaryDTO,
    AllStarPlayerPerformanceDTO,
)
from bot.schemas.team import TeamStandingEntryDTO
from tests.conftest import (
    MockStatsProvider,
    create_mock_callback,
)


@pytest.fixture(autouse=True)
def setup_ground_truth_providers():
    """Ensure MockStatsProvider is active for all archive and player handlers."""
    mock_provider = MockStatsProvider()
    set_archive_stats_provider(mock_provider)
    set_stats_provider(mock_provider)
    yield


# ==============================================================================
# 3.A Historical Team Standings Ground Truth
# ==============================================================================
def test_ground_truth_golden_state_warriors_2016():
    """2015-16 GSW: 73 W, 9 L, 89.0% Win rate, GB '-'."""
    wins = 73
    losses = 9
    calc_pct = wins / (wins + losses)  # 73 / 82 = 0.8902439...
    raw_float = 0.8902

    # String format check
    assert format_pct_val(calc_pct) == "89.0%"
    assert format_pct_val(raw_float) == "89.0%"

    entry = TeamStandingEntryDTO(
        team_id=1610612744,
        team_name="Golden State Warriors",
        abbreviation="GSW",
        conference="West",
        rank=1,
        wins=wins,
        losses=losses,
        win_pct=calc_pct,
        games_back="-",
        streak="W19",
        l10="9-1",
    )
    grid_output = format_standings_grid([entry])
    data_line = grid_output.split("\n")[2]

    assert len(data_line) == 28
    assert "GSW" in data_line
    assert "73-9" in data_line
    assert "89.0%" in data_line
    assert "   -" in data_line or " - " in data_line


def test_ground_truth_chicago_bulls_1996():
    """1995-96 CHI: 72 W, 10 L, 87.8% Win rate."""
    wins = 72
    losses = 10
    calc_pct = wins / (wins + losses)  # 72 / 82 = 0.8780487...
    raw_float = 0.8780

    assert format_pct_val(calc_pct) == "87.8%"
    assert format_pct_val(raw_float) == "87.8%"

    row = {
        "rank": 1,
        "team": "CHI",
        "w_l": f"{wins}-{losses}",
        "win_pct": calc_pct,
        "gb": "-",
        "strk": "W12",
    }
    table_str = format_standings_table([row])
    data_line = table_str.split("\n")[2]

    assert len(data_line) == 28
    assert "CHI" in data_line
    assert "72-10" in data_line
    assert "87.8%" in data_line


def test_ground_truth_charlotte_bobcats_2012():
    """2011-12 CHA: 7 W, 59 L, 10.6% Win rate (lockout season record)."""
    wins = 7
    losses = 59
    calc_pct = wins / (wins + losses)  # 7 / 66 = 0.1060606...
    raw_float = 0.1061

    assert format_pct_val(calc_pct) == "10.6%"
    assert format_pct_val(raw_float) == "10.6%"

    entry = TeamStandingEntryDTO(
        team_id=1610612766,
        team_name="Charlotte Bobcats",
        abbreviation="CHA",
        conference="East",
        rank=15,
        wins=wins,
        losses=losses,
        win_pct=calc_pct,
        games_back="65.5",
        streak="L25",
        l10="1-9",
    )
    grid_output = format_standings_grid([entry])
    data_line = grid_output.split("\n")[2]

    assert len(data_line) == 28
    assert "CHA" in data_line
    assert " 7-59" in data_line
    assert "10.6%" in data_line
    assert "65.5" in data_line


# ==============================================================================
# 3.B All-Star Games Box-Scores Ground Truth
# ==============================================================================
@pytest.mark.asyncio
async def test_all_star_game_1998_ground_truth():
    """1998 ASG (Madison Square Garden): East 135 - 114 West. MVP: Michael Jordan (23 PTS, 6 REB, 8 AST)."""
    provider = MockStatsProvider()
    summary = await provider.get_all_star_game_summary("1997-98")

    assert summary.season == "1997-98"
    assert summary.team_1_score == 135
    assert summary.team_2_score == 114
    assert summary.mvp_name == "Michael Jordan"
    assert summary.mvp_player_id == 893

    # Check Jordan boxscore
    jordan_box = next((p for p in summary.box_score if p.player_id == 893), None)
    assert jordan_box is not None
    assert jordan_box.pts == 23
    assert jordan_box.reb == 6
    assert jordan_box.ast == 8
    assert jordan_box.stl == 3
    # Check field goal mathematics
    assert jordan_box.fgm == 10
    assert jordan_box.fga == 18
    assert jordan_box.fg_pct == round(10 / 18 * 100, 1)

    # Check Kobe Bryant boxscore
    kobe_box = next((p for p in summary.box_score if p.player_id == 977), None)
    assert kobe_box is not None
    assert kobe_box.pts == 18
    assert kobe_box.reb == 6
    assert kobe_box.fgm == 7
    assert kobe_box.fga == 16
    assert kobe_box.fg_pct == round(7 / 16 * 100, 1)


@pytest.mark.asyncio
async def test_all_star_game_2020_ground_truth():
    """2020 ASG (Chicago, Elam Ending): Team LeBron 157 - 155 Team Giannis. MVP: Kawhi Leonard (30 PTS, 8 3PM)."""
    provider = MockStatsProvider()
    summary = await provider.get_all_star_game_summary("2019-20")

    assert summary.team_1_score == 157
    assert summary.team_2_score == 155
    assert summary.mvp_name == "Kawhi Leonard"
    assert summary.mvp_player_id == 202695

    kawhi_box = next((p for p in summary.box_score if p.player_id == 202695), None)
    assert kawhi_box is not None
    assert kawhi_box.pts == 30
    assert kawhi_box.fg3m == 8
    assert kawhi_box.fg3a == 14
    assert kawhi_box.fg3_pct == round(8 / 14 * 100, 1)


@pytest.mark.asyncio
async def test_all_star_game_2024_ground_truth():
    """2024 ASG (Indianapolis, scoring record): East 211 - 186 West. MVP: Damian Lillard (39 PTS, 11 3PM)."""
    provider = MockStatsProvider()
    summary = await provider.get_all_star_game_summary("2023-24")

    assert summary.team_1_score == 211
    assert summary.team_2_score == 186
    assert summary.mvp_name == "Damian Lillard"
    assert summary.mvp_player_id == 203081

    lillard_box = next((p for p in summary.box_score if p.player_id == 203081), None)
    assert lillard_box is not None
    assert lillard_box.pts == 39
    assert lillard_box.fg3m == 11
    assert lillard_box.fg3a == 23
    assert lillard_box.fg3_pct == round(11 / 23 * 100, 1)


# ==============================================================================
# 3.C Interactive ASG -> Participant Card -> Contextual Return Workflow
# ==============================================================================
@pytest.mark.asyncio
async def test_e2e_all_star_drill_down_and_contextual_return():
    """E2E Test: ASG 1997-98 -> Click Michael Jordan -> View Card -> Click return button -> Back to ASG."""
    # Step 1: User navigates to 1997-98 All-Star Game
    cb_data = ArchiveNavCallback(action="all_star", season_id="1997-98", decade="1990s")
    cb_asg = create_mock_callback(cb_data.pack())

    await callback_all_star(cb_asg, cb_data)

    assert cb_asg.answer.called
    edit_mock = cb_asg.message.edit_text if cb_asg.message.edit_text.called else cb_asg.message.edit_caption
    sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""

    assert "135 : 114" in sent_text
    assert "Michael Jordan" in sent_text
    assert "23 PTS" in sent_text

    markup = edit_mock.call_args.kwargs.get("reply_markup")
    assert markup is not None
    buttons = [btn for row in markup.inline_keyboard for btn in row]

    # Verify participant button exists for Michael Jordan
    mj_btn = next((b for b in buttons if "Michael Jordan" in b.text), None)
    assert mj_btn is not None

    # Step 2: Click Michael Jordan button to drill down into player profile
    pnav_cb_data = PlayerNavCallback.unpack(mj_btn.callback_data)
    assert pnav_cb_data.player_id == 893
    assert pnav_cb_data.action == "card"
    assert "allstar_1997_98_1990s" in pnav_cb_data.back_to

    cb_player = create_mock_callback(mj_btn.callback_data)
    await handle_player_nav_callback(cb_player, pnav_cb_data)

    assert cb_player.answer.called
    player_card_mock = cb_player.message.edit_caption if cb_player.message.edit_caption.called else cb_player.message.edit_text
    player_markup = player_card_mock.call_args.kwargs.get("reply_markup")
    assert player_markup is not None

    # Step 3: Verify back button "⬅️ В All-Star Game" exists and routes back
    player_buttons = [btn for row in player_markup.inline_keyboard for btn in row]
    return_btn = next((b for b in player_buttons if "В All-Star Game" in b.text), None)
    assert return_btn is not None

    return_cb_data = ArchiveNavCallback.unpack(return_btn.callback_data)
    assert return_cb_data.action == "all_star"
    assert return_cb_data.season_id == "1997-98"
    assert return_cb_data.decade == "1990s"

    # Step 4: Click return button and verify return to ASG screen
    cb_return = create_mock_callback(return_btn.callback_data)
    await callback_all_star(cb_return, return_cb_data)
    assert cb_return.answer.called
