"""Unit tests for Sprint 5.2 core requirements:
- Network adapter resultSets vs resultSet handling without KeyError
- Monospace grid width guarantees (<= 30 chars per line)
- John Hollinger Game Score on historical NBA records (Jordan 69, Kobe 81)
- Boundary conditions for TS%, eFG%, AST/TOV, 3PAr, FTr
- Immutability of Pydantic v2 DTOs (frozen=True)
- Green advantage indicator 🟢 rules (higher is better, except for TOV where lower is better)
"""
import pytest
from pydantic import ValidationError

from bot.analytics.feature_extractor import FeatureExtractor
from bot.presentation.grid_formatter import (
    MAX_GRID_WIDTH,
    _format_stat_pair,
    format_head_to_head_tables,
    format_head_to_head_screen,
    format_standings_grid,
    pad_cell,
    render_table,
)
from bot.schemas.compare import HeadToHeadCompareDTO, PlayerCompareItemDTO
from bot.schemas.ml_features import AIAnalyticsPayloadDTO, OfficialMetricsDTO
from bot.schemas.team import TeamStandingEntryDTO
from bot.services.base_stats_provider import StatsServiceUnavailableError
from bot.services.nba_api_adapter import safe_extract_result_set


# ---------------------------------------------------------------------------
# 1. Network Adapter ResultSet Resilience
# ---------------------------------------------------------------------------
def test_safe_extract_result_set_with_result_sets_array():
    """Verify safe extraction handles modern nba_api responses with 'resultSets' list."""
    raw_data = {
        "resultSets": [
            {"name": "Standings", "headers": ["TeamID", "WINS"], "rowSet": [[1, 50]]},
            {"name": "OtherTable", "headers": ["X"], "rowSet": [[99]]},
        ]
    }
    extracted = safe_extract_result_set(raw_data, target_name="Standings")
    assert extracted["name"] == "Standings"
    assert extracted["headers"] == ["TeamID", "WINS"]
    assert extracted["rowSet"] == [[1, 50]]


def test_safe_extract_result_set_with_legacy_result_set_dict():
    """Verify safe extraction handles legacy nba_api responses with 'resultSet' dict without KeyError."""
    raw_data = {
        "resultSet": {
            "name": "CommonPlayerInfo",
            "headers": ["DISPLAY_FIRST_LAST", "JERSEY"],
            "rowSet": [["Stephen Curry", "30"]],
        }
    }
    extracted = safe_extract_result_set(raw_data, target_name="CommonPlayerInfo")
    assert extracted["headers"] == ["DISPLAY_FIRST_LAST", "JERSEY"]
    assert extracted["rowSet"][0][0] == "Stephen Curry"


def test_safe_extract_result_set_fallback_first():
    """Verify fallback to first result set when target_name is not specified or single table."""
    raw_data = {
        "resultSets": [
            {"name": "SingleTable", "headers": ["A", "B"], "rowSet": [[1, 2]]}
        ]
    }
    extracted = safe_extract_result_set(raw_data)
    assert extracted["name"] == "SingleTable"


def test_safe_extract_result_set_invalid_structure_raises_service_unavailable():
    """Verify unknown payload structure safely raises StatsServiceUnavailableError."""
    with pytest.raises(StatsServiceUnavailableError):
        safe_extract_result_set({"unexpected_key": 123})

    with pytest.raises(StatsServiceUnavailableError):
        safe_extract_result_set("not_a_dict")


# ---------------------------------------------------------------------------
# 2. Historical Hollinger Game Score Benchmark Tests
# ---------------------------------------------------------------------------
def test_hollinger_game_score_michael_jordan_69_pts():
    """Verify John Hollinger's Game Score formula on Michael Jordan's 69-point career game (28.03.1990).
    Expected GmSc = 64.6.
    """
    gmsc = FeatureExtractor.calculate_game_score(
        pts=69.0,
        fgm=23.0,
        fga=37.0,
        ftm=21.0,
        fta=23.0,
        oreb=7.0,
        dreb=11.0,
        stl=4.0,
        ast=6.0,
        blk=1.0,
        pf=5.0,
        tov=2.0,
    )
    assert gmsc == 64.6


def test_hollinger_game_score_kobe_bryant_81_pts():
    """Verify John Hollinger's Game Score formula on Kobe Bryant's 81-point game (22.01.2006).
    Expected GmSc = 63.5.
    """
    gmsc = FeatureExtractor.calculate_game_score(
        pts=81.0,
        fgm=28.0,
        fga=46.0,
        ftm=18.0,
        fta=20.0,
        oreb=2.0,
        dreb=4.0,
        stl=3.0,
        ast=2.0,
        blk=1.0,
        pf=1.0,
        tov=3.0,
    )
    assert gmsc == 63.5


# ---------------------------------------------------------------------------
# 3. Official Metrics Boundary Conditions
# ---------------------------------------------------------------------------
def test_true_shooting_percentage_boundary_conditions():
    """Verify TS% returns 0.0 when attempts or denominator is 0."""
    assert FeatureExtractor.calculate_ts_pct(pts=0.0, fga=0.0, fta=0.0) == 0.0
    assert FeatureExtractor.calculate_ts_pct(pts=10.0, fga=0.0, fta=0.0) == 0.0
    assert FeatureExtractor.calculate_ts_pct(pts=-5.0, fga=10.0, fta=2.0) == 0.0


def test_effective_fg_percentage_boundary_conditions():
    """Verify eFG% returns 0.0 when FGA is 0."""
    assert FeatureExtractor.calculate_efg_pct(fgm=0.0, fg3m=0.0, fga=0.0) == 0.0
    assert FeatureExtractor.calculate_efg_pct(fgm=5.0, fg3m=2.0, fga=0.0) == 0.0


def test_ast_to_tov_ratio_boundary_conditions():
    """Verify AST/TOV ratio when TOV is 0 returns float(AST)."""
    assert FeatureExtractor.calculate_ast_to_tov_ratio(ast=8.0, tov=0.0) == 8.0
    assert FeatureExtractor.calculate_ast_to_tov_ratio(ast=0.0, tov=0.0) == 0.0
    assert FeatureExtractor.calculate_ast_to_tov_ratio(ast=9.0, tov=3.0) == 3.0


def test_attempt_rates_and_stocks():
    """Verify 3PAr, FTr, and Stocks formulas."""
    assert FeatureExtractor.calculate_three_point_attempt_rate(fg3a=6.0, fga=15.0) == 0.400
    assert FeatureExtractor.calculate_three_point_attempt_rate(fg3a=5.0, fga=0.0) == 0.0
    assert FeatureExtractor.calculate_free_throw_attempt_rate(fta=4.0, fga=16.0) == 0.250
    assert FeatureExtractor.calculate_free_throw_attempt_rate(fta=4.0, fga=0.0) == 0.0
    assert FeatureExtractor.calculate_stocks(stl=1.4, blk=0.8) == 2.2


# ---------------------------------------------------------------------------
# 4. Pydantic v2 DTO Immutability (frozen=True)
# ---------------------------------------------------------------------------
def test_comparison_dto_immutability():
    """Verify PlayerCompareItemDTO, HeadToHeadCompareDTO, and OfficialMetricsDTO are frozen."""
    metrics = OfficialMetricsDTO(
        game_score=21.4,
        true_shooting_pct=0.642,
        effective_fg_pct=0.587,
        ast_to_tov_ratio=2.85,
        three_point_attempt_rate=0.580,
        free_throw_attempt_rate=0.240,
        stocks_per_game=1.1,
    )
    with pytest.raises(ValidationError):
        metrics.game_score = 30.0

    p1 = PlayerCompareItemDTO(
        player_id=201939,
        player_name="Stephen Curry",
        team_abbreviation="GSW",
        position="G",
        season="2024-25",
        pts=26.4,
        reb=4.5,
        ast=5.1,
        stl=0.7,
        blk=0.4,
        tov=2.2,
        fg_pct=0.485,
        fg3_pct=0.412,
        ft_pct=0.915,
        official_metrics=metrics,
    )
    with pytest.raises(ValidationError):
        p1.pts = 35.0

    compare_dto = HeadToHeadCompareDTO(
        player_1=p1,
        player_2=p1,
        llm_ai_verdict=AIAnalyticsPayloadDTO(player_id=201939, season="2024-25"),
    )
    with pytest.raises(ValidationError):
        compare_dto.player_1 = None


# ---------------------------------------------------------------------------
# 5. Advantage Indicator 🟢 Rules (Higher is Better, except TOV)
# ---------------------------------------------------------------------------
def test_advantage_indicator_logic():
    """Verify 🟢 assignment: PTS (higher is better), TOV (lower is better), Tie (no indicator)."""
    # Higher is better
    s1, s2 = _format_stat_pair(30.0, 25.0)
    assert "🟢" in s1
    assert "🟢" not in s2

    s1, s2 = _format_stat_pair(20.0, 28.0)
    assert "🟢" not in s1
    assert "🟢" in s2

    # Lower is better (TOV)
    s1, s2 = _format_stat_pair(2.1, 3.5, lower_is_better=True)
    assert "🟢" in s1
    assert "🟢" not in s2

    s1, s2 = _format_stat_pair(4.0, 1.8, lower_is_better=True)
    assert "🟢" not in s1
    assert "🟢" in s2

    # Tied values
    s1, s2 = _format_stat_pair(25.0, 25.0)
    assert "🟢" not in s1
    assert "🟢" not in s2


# ---------------------------------------------------------------------------
# 6. Monospace Table Width Hard Limit (<= 30 Chars)
# ---------------------------------------------------------------------------
def test_standings_grid_width_strict_limit():
    """Verify standings table lines are exactly 28 characters and <= 30."""
    teams = [
        TeamStandingEntryDTO(
            team_id=1,
            team_name="Oklahoma City Thunder",
            abbreviation="OKC",
            conference="West",
            rank=1,
            wins=64,
            losses=18,
            win_pct=0.780,
            games_back="-",
            streak="W12",
        ),
        TeamStandingEntryDTO(
            team_id=2,
            team_name="Utah Jazz",
            abbreviation="UTA",
            conference="West",
            rank=15,
            wins=22,
            losses=60,
            win_pct=0.268,
            games_back="42.0",
            streak="L1",
        ),
    ]
    grid = format_standings_grid(teams)
    for line in grid.split("\n"):
        assert len(line) <= MAX_GRID_WIDTH
        assert len(line) == 28


def test_comparison_table_width_strict_limit():
    """Verify Head-to-Head comparison tables have all lines strictly <= 30 chars."""
    m1 = OfficialMetricsDTO(
        game_score=21.4,
        true_shooting_pct=0.642,
        effective_fg_pct=0.587,
        ast_to_tov_ratio=2.85,
        three_point_attempt_rate=0.580,
        free_throw_attempt_rate=0.240,
        stocks_per_game=1.1,
    )
    m2 = OfficialMetricsDTO(
        game_score=26.8,
        true_shooting_pct=0.617,
        effective_fg_pct=0.548,
        ast_to_tov_ratio=2.45,
        three_point_attempt_rate=0.410,
        free_throw_attempt_rate=0.390,
        stocks_per_game=1.9,
    )
    p1 = PlayerCompareItemDTO(
        player_id=201939,
        player_name="Stephen Curry",
        team_abbreviation="GSW",
        position="G",
        season="2024-25",
        pts=26.4,
        reb=4.5,
        ast=5.1,
        stl=0.7,
        blk=0.4,
        tov=2.2,
        fg_pct=0.485,
        fg3_pct=0.412,
        ft_pct=0.915,
        official_metrics=m1,
    )
    p2 = PlayerCompareItemDTO(
        player_id=1629029,
        player_name="Luka Doncic",
        team_abbreviation="DAL",
        position="G",
        season="2024-25",
        pts=33.9,
        reb=9.2,
        ast=9.8,
        stl=1.4,
        blk=0.5,
        tov=3.1,
        fg_pct=0.462,
        fg3_pct=0.380,
        ft_pct=0.782,
        official_metrics=m2,
    )
    dto = HeadToHeadCompareDTO(
        player_1=p1,
        player_2=p2,
        llm_ai_verdict=AIAnalyticsPayloadDTO(player_id=201939, season="2024-25"),
    )

    basic_tbl, adv_tbl = format_head_to_head_tables(dto)
    for line in basic_tbl.split("\n"):
        assert len(line) <= MAX_GRID_WIDTH, f"Basic line '{line}' len={len(line)} > {MAX_GRID_WIDTH}"

    for line in adv_tbl.split("\n"):
        assert len(line) <= MAX_GRID_WIDTH, f"Advanced line '{line}' len={len(line)} > {MAX_GRID_WIDTH}"

    # Also verify full screen layout contains headers and AI Lab banner
    screen = format_head_to_head_screen(dto)
    assert "⚖️ <b>СРАВНЕНИЕ ИГРОКОВ (2024-25)</b>" in screen
    assert "Stephen Curry" in screen
    assert "Luka Doncic" in screen
    assert "🧠 <b>НЕЙРОСЕТЕВОЙ АНАЛИЗ (AI LAB)</b>" not in screen
    assert "Спринт 6" not in screen
