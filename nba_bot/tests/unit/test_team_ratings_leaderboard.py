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
from bot.services.nba_api_adapter import NBAApiAdapter
from bot.analytics.rules.team_ratings_history import calculate_historical_team_ratings


@pytest.fixture
def mock_30_teams() -> list[TeamAdvancedStatsDTO]:
    """Build list of 30 teams with real historical ratings."""
    teams = calculate_historical_team_ratings("2023-24")
    if teams:
        return teams

    from bot.analytics.rules.franchise_lineage import TEAM_ID_TO_ABBR
    res = []
    for idx, (team_id, abbr) in enumerate(TEAM_ID_TO_ABBR.items(), 1):
        res.append(
            TeamAdvancedStatsDTO(
                team_id=team_id,
                team_name=abbr,
                team_abbreviation=abbr,
                pace=99.5,
                ortg=round(118.0 - idx * 0.3, 1),
                drtg=round(108.0 + idx * 0.3, 1),
                net_rating=round((118.0 - idx * 0.3) - (108.0 + idx * 0.3), 1),
                pace_rank=idx,
                ortg_rank=idx,
                drtg_rank=idx,
                pts_per_game=115.0,
                opp_pts_per_game=115.0,
            )
        )
    return res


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
    assert "125.2" in data_lines[0]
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

    # Minnesota Timberwolves (MIN) has lowest DRTG (111.0, rank 1)
    assert "MIN" in data_lines[0]
    assert "111.0" in data_lines[0]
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


def test_team_ratings_strict_sequential_ranks_no_rank_jump():
    """Verify that rank labels strictly match 1..10 in order, preventing desync artifacts (e.g. #14 on row 9)."""
    # Create 10 dummy teams where static ortg_rank is deliberately scrambled
    scrambled_teams = []
    fake_ranks = [1, 2, 3, 4, 5, 6, 7, 8, 14, 8]  # Note row 9 has 14, row 10 has 8
    for i in range(10):
        scrambled_teams.append(
            TeamAdvancedStatsDTO(
                team_id=1610612737 + i,
                team_name=f"Team {i}",
                team_abbreviation=f"T{i:02d}",
                pace=98.0,
                ortg=120.0 - i,  # Monotonically descending: 120.0, 119.0, ... 111.0
                drtg=110.0 + i,
                net_rating=10.0 - 2 * i,
                pace_rank=15,
                ortg_rank=fake_ranks[i],  # Scrambled static rank!
                drtg_rank=fake_ranks[i],
                pts_per_game=115.0,
                opp_pts_per_game=115.0,
            )
        )

    text = format_team_ratings_table(scrambled_teams, metric="ortg", page=1, per_page=10)
    lines = [l for l in text.splitlines() if re.match(r"^\s*\d+\s+T\d{2}", l)]
    assert len(lines) == 10

    # Ensure every single row i (0..9) has rank label #(i+1)
    for idx, line in enumerate(lines, start=1):
        assert f"#{idx}" in line, f"Row {idx} does not have expected rank label #{idx}: '{line}'"

    # Explicitly check row 9 and row 10: MUST be #9 and #10, NEVER #14
    assert "#9" in lines[8]
    assert "#14" not in lines[8], "Row 9 still contained corrupted #14 rank artifact!"
    assert "#10" in lines[9]


@pytest.mark.asyncio
async def test_team_ratings_preseason_status_2026_27():
    """Verify 2026-27 preseason status: 0 games played returns empty list and renders stub."""
    adapter = NBAApiAdapter()
    adapter.cache.get = AsyncMock(return_value=None)
    adapter.cache.set = AsyncMock()

    # When 0 regular season games played:
    ratings = await adapter.get_league_team_ratings(season="2026-27")
    assert ratings == []

    # Presenter output verification
    text = format_team_ratings_table(ratings, metric="ortg", season="2026-27")
    assert "МЕТРИКИ ФОРМИРУЮТСЯ ЛИГОЙ" in text
    assert "Официальный расчет" in text
    assert "ORTG/DRTG начнется" in text
    assert "со старта регулярного" in text

    # Verify all lines inside <pre> are strictly <= 28 chars
    match = re.search(r"<pre>(.*?)</pre>", text, re.DOTALL)
    assert match is not None
    for line in match.group(1).strip().splitlines():
        assert len(line) <= 28, f"Stub line '{line}' exceeds 28 chars ({len(line)})"

    # Handler verification
    from bot.keyboards.team import get_team_ratings_preseason_kb
    kb = get_team_ratings_preseason_kb(metric="ortg")
    all_buttons = [btn for row in kb.inline_keyboard for btn in row]
    history_btn = next((b for b in all_buttons if "Итоги сезона 2025-26" in b.text), None)
    assert history_btn is not None
    cb = TeamRatingsCallback.unpack(history_btn.callback_data)
    assert cb.season == "2025-26"
    assert cb.metric == "ortg"


@pytest.mark.asyncio
async def test_historical_team_ratings_1995_96():
    """Verify historical team ratings engine produces authentic 1995-96 rankings with Bulls and Sonics."""
    adapter = NBAApiAdapter()
    adapter.cache.get = AsyncMock(return_value=None)
    adapter.cache.set = AsyncMock()

    ratings = await adapter.get_league_team_ratings(season="1995-96")
    assert len(ratings) == 29

    # Sort descending by ORTG
    sorted_ortg = sorted(ratings, key=lambda t: -(t.ortg or 0))

    # Bulls (CHI) should be #1 in ORTG
    bulls = sorted_ortg[0]
    assert bulls.abbreviation == "CHI" or bulls.team_tri == "CHI"
    assert bulls.ortg is not None and bulls.ortg >= 114.0
    assert bulls.net_rating is not None and bulls.net_rating > 10.0

    # Top-tier offenses in 1995-96
    assert len(sorted_ortg) >= 28
    assert sorted_ortg[1].ortg is not None and sorted_ortg[1].ortg >= 112.0

    # Formatted table verification
    text = format_team_ratings_table(ratings, metric="ortg", page=1, per_page=10, season="1995-96")
    assert "1995-96" in text
    assert "CHI" in text


def test_archive_keyboard_and_callback():
    """Verify ArchiveRatingsCallback and get_archive_ratings_kb wiring."""
    from bot.keyboards.archive import (
        ArchiveRatingsCallback,
        get_archive_ratings_kb,
        get_season_card_kb,
    )

    # 1. Season card has ratings button
    card_kb = get_season_card_kb("1995-96", decade="1990s")
    all_buttons = [btn for row in card_kb.inline_keyboard for btn in row]
    ratings_btn = next((b for b in all_buttons if "Рейтинги лиги" in b.text), None)
    assert ratings_btn is not None
    cb = ArchiveRatingsCallback.unpack(ratings_btn.callback_data)
    assert cb.season_id == "1995-96"
    assert cb.decade == "1990s"
    assert cb.metric == "ortg"

    # 2. Archive ratings keyboard has return to season card button
    arch_kb = get_archive_ratings_kb("1995-96", decade="1990s", metric="ortg", page=1, total_pages=3)
    arch_buttons = [btn for row in arch_kb.inline_keyboard for btn in row]
    return_btn = next((b for b in arch_buttons if "В карточку сезона" in b.text), None)
    assert return_btn is not None
    from bot.keyboards.archive import ArchiveNavCallback
    nav_cb = ArchiveNavCallback.unpack(return_btn.callback_data)
    assert nav_cb.action == "season"
    assert nav_cb.season_id == "1995-96"
    assert nav_cb.decade == "1990s"


@pytest.mark.asyncio
async def test_callback_archive_ratings_handler_execution():
    """Verify callback_archive_ratings handler renders historical ratings table with return button."""
    from bot.handlers.archive import callback_archive_ratings
    from bot.keyboards.archive import ArchiveRatingsCallback

    callback = MagicMock()
    callback.answer = AsyncMock()
    callback.message = MagicMock()
    callback.message.photo = None
    callback.message.edit_text = AsyncMock()

    cb_data = ArchiveRatingsCallback(season_id="1995-96", metric="ortg", page=1, decade="1990s")
    await callback_archive_ratings(callback, cb_data)

    callback.answer.assert_awaited_once()
    callback.message.edit_text.assert_awaited_once()
    called_args = callback.message.edit_text.call_args[1]
    assert "🎯 <b>РЕЙТИНГ АТАКИ (ORTG) • 1995-96</b>" in called_args["text"]
    assert "CHI" in called_args["text"]
    assert called_args["reply_markup"] is not None
