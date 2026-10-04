"""Unit tests for Teams Hub Offensive & Defensive Ratings Leaderboards."""
import re
from unittest.mock import AsyncMock, MagicMock, patch
import pytest

from bot.handlers.team import callback_team_ratings, set_team_stats_provider
from bot.keyboards.team import (
    TeamNavCallback,
    TeamRatingsCallback,
    get_team_ratings_kb,
    get_teams_hub_kb,
)
from bot.presentation.grid_formatter import format_team_ratings_table
from bot.schemas.team import TeamAdvancedStatsDTO
from bot.services.nba_api_adapter import (
    NBAApiAdapter,
    OFFICIAL_TEAM_ADVANCED_METRICS_BASELINE,
)


@pytest.fixture
def mock_30_teams() -> list[TeamAdvancedStatsDTO]:
    """Build list of 30 teams with official baseline metrics."""
    from bot.analytics.rules.franchise_lineage import TEAM_ID_TO_ABBR

    teams = []
    for team_id, metrics in OFFICIAL_TEAM_ADVANCED_METRICS_BASELINE.items():
        abbr = TEAM_ID_TO_ABBR.get(team_id, "NBA")
        teams.append(
            TeamAdvancedStatsDTO(
                team_id=team_id,
                team_name=abbr,
                team_abbreviation=abbr,
                pace=metrics["pace"],
                ortg=metrics["ortg"],
                drtg=metrics["drtg"],
                net_rating=metrics.get("net", round(metrics["ortg"] - metrics["drtg"], 1)),
                pace_rank=metrics.get("p_rk", 15),
                ortg_rank=metrics.get("o_rk", 15),
                drtg_rank=metrics.get("d_rk", 15),
                pts_per_game=metrics.get("ppg", 115.0),
                opp_pts_per_game=metrics.get("opp", 115.0),
            )
        )
    return teams


@pytest.mark.asyncio
async def test_get_league_team_ratings_adapter_baseline():
    """Verify get_league_team_ratings returns all 30 NBA teams with valid metrics."""
    adapter = NBAApiAdapter()
    adapter.cache.get = AsyncMock(return_value=None)
    adapter.cache.set = AsyncMock()

    ratings = await adapter.get_league_team_ratings(season="2024-25")
    assert len(ratings) == 30

    # Ensure every team has valid non-empty stats and abbreviation
    for team in ratings:
        assert team.team_id > 0
        assert team.abbreviation is not None
        assert len(team.abbreviation) >= 2
        assert team.ortg is not None and team.ortg > 80.0
        assert team.drtg is not None and team.drtg > 80.0
        assert team.ortg_rank is not None and 1 <= team.ortg_rank <= 30
        assert team.drtg_rank is not None and 1 <= team.drtg_rank <= 30


def test_team_ratings_ortg_sorting(mock_30_teams):
    """Verify ORTG leaderboard is strictly sorted descending (best offense #1)."""
    text = format_team_ratings_table(mock_30_teams, metric="ortg", page=1, per_page=10)

    assert "🎯 <b>РЕЙТИНГ АТАКИ (ORTG)</b>" in text
    assert "💡 ORTG — набранные очки на 100 владений (норма ~115.0)" in text

    # Boston Celtics should be #1 in ORTG (122.2, rank 1)
    lines = text.split("\n")
    data_lines = [l for l in lines if re.match(r"^\s*\d+\s+[A-Z]{3}", l)]
    assert len(data_lines) == 10

    # Line 1: Boston (BOS)
    assert "BOS" in data_lines[0]
    assert "122.2" in data_lines[0]
    assert "#1" in data_lines[0]

    # Verify numbers are monotonically descending
    extracted_ratings = []
    for line in data_lines:
        match = re.search(r"(\d{3}\.\d)", line)
        if match:
            extracted_ratings.append(float(match.group(1)))

    assert len(extracted_ratings) == 10
    assert extracted_ratings == sorted(extracted_ratings, reverse=True)


def test_team_ratings_drtg_sorting(mock_30_teams):
    """Verify DRTG leaderboard is strictly sorted ascending (best defense #1, lowest DRTG)."""
    text = format_team_ratings_table(mock_30_teams, metric="drtg", page=1, per_page=10)

    assert "🛡 <b>РЕЙТИНГ ЗАЩИТЫ (DRTG)</b>" in text
    assert "💡 DRTG — пропущенные очки на 100 владений (меньше = лучше)" in text

    lines = text.split("\n")
    data_lines = [l for l in lines if re.match(r"^\s*\d+\s+[A-Z]{3}", l)]
    assert len(data_lines) == 10

    # Minnesota Timberwolves (MIN) has lowest DRTG (108.4, rank 1)
    assert "MIN" in data_lines[0]
    assert "108.4" in data_lines[0]
    assert "#1" in data_lines[0]

    # Verify numbers are monotonically ascending
    extracted_ratings = []
    for line in data_lines:
        match = re.search(r"(\d{3}\.\d)", line)
        if match:
            extracted_ratings.append(float(match.group(1)))

    assert len(extracted_ratings) == 10
    assert extracted_ratings == sorted(extracted_ratings, reverse=False)


def test_team_ratings_pagination(mock_30_teams):
    """Verify pagination correctly chunks 30 teams into 3 pages of 10."""
    p1 = format_team_ratings_table(mock_30_teams, metric="ortg", page=1, per_page=10)
    p2 = format_team_ratings_table(mock_30_teams, metric="ortg", page=2, per_page=10)
    p3 = format_team_ratings_table(mock_30_teams, metric="ortg", page=3, per_page=10)

    assert "Страница 1 из 3" in p1
    assert "Страница 2 из 3" in p2
    assert "Страница 3 из 3" in p3

    # Check first item indices
    assert " 1   BOS" in p1
    assert "11   " in p2
    assert "21   " in p3


def test_team_ratings_monospace_grid_geometry(mock_30_teams):
    """Verify every line inside <pre> is strictly <= 28 chars (24-28 chars range)."""
    for metric in ("ortg", "drtg"):
        for page in (1, 2, 3):
            text = format_team_ratings_table(mock_30_teams, metric=metric, page=page, per_page=10)
            match = re.search(r"<pre>(.*?)</pre>", text, re.DOTALL)
            assert match is not None, "Table must be wrapped in <pre>...</pre>"
            pre_content = match.group(1).strip()
            table_lines = pre_content.split("\n")

            assert len(table_lines) == 12  # header + divider + 10 teams

            for line in table_lines:
                line_len = len(line)
                assert line_len <= 28, f"Line exceeds 28 chars limit: '{line}' ({line_len})"
                assert 24 <= line_len <= 28, f"Line outside 24-28 chars range: '{line}' ({line_len})"


def test_team_hub_keyboard_has_ratings_button():
    """Verify get_teams_hub_kb includes the new ratings button."""
    kb = get_teams_hub_kb()
    all_buttons = [btn for row in kb.inline_keyboard for btn in row]
    ratings_btn = next((b for b in all_buttons if "Рейтинги лиги" in b.text), None)

    assert ratings_btn is not None
    assert "📈" in ratings_btn.text
    cb = TeamRatingsCallback.unpack(ratings_btn.callback_data)
    assert cb.metric == "ortg"
    assert cb.page == 1


def test_team_ratings_keyboard_tabs_and_pagination():
    """Verify get_team_ratings_kb has tab switcher and pagination buttons."""
    # Page 1, ORTG active
    kb_ortg_1 = get_team_ratings_kb(metric="ortg", page=1, total_pages=3)
    assert len(kb_ortg_1.inline_keyboard) == 3

    # Row 1: tabs
    tab_row = kb_ortg_1.inline_keyboard[0]
    assert "🔹 🎯 Атака (ORTG)" in tab_row[0].text
    assert "🛡 Защита (DRTG)" in tab_row[1].text

    # Row 2: pagination on page 1
    pag_row = kb_ortg_1.inline_keyboard[1]
    assert pag_row[0].text == "◀️ Пред"
    assert pag_row[0].callback_data == "noop"
    assert pag_row[1].text == "Стр. 1/3"
    assert pag_row[2].text == "След ▶️"
    next_cb = TeamRatingsCallback.unpack(pag_row[2].callback_data)
    assert next_cb.page == 2
    assert next_cb.metric == "ortg"

    # Page 2, DRTG active
    kb_drtg_2 = get_team_ratings_kb(metric="drtg", page=2, total_pages=3)
    tab_row_drtg = kb_drtg_2.inline_keyboard[0]
    assert "🎯 Атака (ORTG)" in tab_row_drtg[0].text
    assert "🔹 🛡 Защита (DRTG)" in tab_row_drtg[1].text

    pag_row_2 = kb_drtg_2.inline_keyboard[1]
    prev_cb_2 = TeamRatingsCallback.unpack(pag_row_2[0].callback_data)
    assert prev_cb_2.page == 1
    assert prev_cb_2.metric == "drtg"
    assert pag_row_2[1].text == "Стр. 2/3"
    next_cb_2 = TeamRatingsCallback.unpack(pag_row_2[2].callback_data)
    assert next_cb_2.page == 3
    assert next_cb_2.metric == "drtg"

    # Row 3: navigation
    nav_row = kb_drtg_2.inline_keyboard[2]
    assert nav_row[0].text == "⬅️ В меню команд"
    assert nav_row[1].text == "🏠 Главное меню"


@pytest.mark.asyncio
async def test_callback_team_ratings_handler_execution():
    """Verify callback_team_ratings handler renders content and updates markup without error."""
    mock_provider = AsyncMock()
    mock_provider.get_league_team_ratings.return_value = [
        TeamAdvancedStatsDTO(
            team_id=1610612738,
            team_name="Boston Celtics",
            team_abbreviation="BOS",
            pace=99.8,
            ortg=122.2,
            drtg=110.6,
            net_rating=11.6,
            pace_rank=18,
            ortg_rank=1,
            drtg_rank=2,
            pts_per_game=120.6,
            opp_pts_per_game=109.2,
        )
    ]
    set_team_stats_provider(mock_provider)

    callback = MagicMock()
    callback.answer = AsyncMock()
    callback.message = MagicMock()
    callback.message.photo = None
    callback.message.edit_text = AsyncMock()

    cb_data = TeamRatingsCallback(metric="ortg", page=1)
    await callback_team_ratings(callback, cb_data)

    callback.answer.assert_awaited_once()
    callback.message.edit_text.assert_awaited_once()
    called_args = callback.message.edit_text.call_args[1]
    assert "🎯 <b>РЕЙТИНГ АТАКИ (ORTG)</b>" in called_args["text"]
    assert "BOS" in called_args["text"]
    assert called_args["reply_markup"] is not None
