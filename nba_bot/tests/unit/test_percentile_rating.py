"""Unit tests for deterministic percentile rating model and visual card presentation."""
import pytest

from tests.fixtures.seed_league_context import RAW_HISTORICAL_LEAGUE_STATS, calculate_season_benchmarks
from bot.presentation.grid_formatter import format_player_rating_card
from bot.schemas.league_context import EraCapabilitiesDTO, SeasonLeagueContextDTO
from bot.schemas.rating import PlayerRatingDTO, SubMetricsDTO
from bot.schemas.stats import PlayerSeasonStatsDTO
from bot.services.cache_service import CacheService
from bot.services.percentile_rating_service import PercentileRatingService


def _get_test_context(season: str) -> SeasonLeagueContextDTO:
    """Helper to construct SeasonLeagueContextDTO with authentic benchmarks."""
    raw_item = next((it for it in RAW_HISTORICAL_LEAGUE_STATS if str(it["season_id"]) == season), RAW_HISTORICAL_LEAGUE_STATS[0])
    benchmarks = calculate_season_benchmarks(season, raw_item)
    return SeasonLeagueContextDTO(
        season=season,
        lg_pts=float(raw_item.get("ppg_per_team") or 100.0),
        lg_ts_pct=raw_item.get("ts_pct"),
        lg_efg_pct=raw_item.get("efg_pct"),
        era_capabilities=EraCapabilitiesDTO.from_flags(season=season, rule_flags=0),
        advanced_payload={"benchmarks": benchmarks},
    )


def test_submetric_score_monotonic_cdf_and_zero_variance():
    """Verify mathematical accuracy of monotonic normal CDF projection into 40–99 scale."""
    # Z = -10.0 -> 40
    assert PercentileRatingService.calculate_submetric_score(-10.0) == 40
    # Z = +10.0 -> 99
    assert PercentileRatingService.calculate_submetric_score(10.0) == 99
    # Z = 0.0 -> 75
    assert PercentileRatingService.calculate_submetric_score(0.0) == 75
    assert PercentileRatingService.calculate_sigmoid_score(0.0) == 75
    # Z = +1.0 -> 93
    assert PercentileRatingService.calculate_submetric_score(1.0) == 93
    # Z = +2.0 -> 98
    assert PercentileRatingService.calculate_submetric_score(2.0) == 98
    # Z = +2.6 -> 99
    assert PercentileRatingService.calculate_submetric_score(2.6) == 99
    # Z = -1.0 -> 50
    assert PercentileRatingService.calculate_submetric_score(-1.0) == 50
    # Z <= -2.5 -> 40
    assert PercentileRatingService.calculate_submetric_score(-2.5) == 40

    # std == 0 protection
    z_zero = PercentileRatingService.calculate_z(25.0, mean=20.0, std=0.0)
    assert z_zero == 0.0
    assert PercentileRatingService.calculate_submetric_score(z_zero) == 75

    inv_z_zero = PercentileRatingService.calculate_inv_z(2.0, mean=2.0, std=0.0)
    assert inv_z_zero == 0.0
    assert PercentileRatingService.calculate_submetric_score(inv_z_zero) == 75


def test_stephen_curry_2015_16_benchmark():
    """Stephen Curry (2015-16, G, elite scoring + impact): OVR >= 97."""
    season = "2015-16"
    context = _get_test_context(season)
    stats = PlayerSeasonStatsDTO(
        season=season,
        gp=79,
        pts_per_game=30.1,
        reb_per_game=5.4,
        oreb_per_game=0.9,
        dreb_per_game=4.6,
        ast_per_game=6.7,
        stl_per_game=2.1,
        blk_per_game=0.2,
        tov_per_game=3.3,
        fg_pct=0.504,
        ft_pct=0.908,
    )
    object.__setattr__(stats, "ts_pct", 0.669)
    object.__setattr__(stats, "game_score", 25.2)

    dto = PercentileRatingService.calculate_rating(
        player_id=201939,
        player_name="Stephen Curry",
        season=season,
        position="G",
        stats=stats,
        context=context,
    )

    assert dto.overall >= 97, f"Expected Curry OVR >= 97, got {dto.overall}"
    assert dto.tier_label == "СУПЕРЗВЕЗДА"
    assert dto.era_badge == "🏀 СОВРЕМ."


def test_lebron_james_2012_13_benchmark():
    """LeBron James (2012-13, F, universal dominator): OVR >= 98."""
    season = "2012-13"
    context = _get_test_context(season)
    stats = PlayerSeasonStatsDTO(
        season=season,
        gp=76,
        pts_per_game=26.8,
        reb_per_game=8.0,
        oreb_per_game=1.3,
        dreb_per_game=6.8,
        ast_per_game=7.3,
        stl_per_game=1.7,
        blk_per_game=0.9,
        tov_per_game=3.0,
        fg_pct=0.565,
        ft_pct=0.753,
    )
    object.__setattr__(stats, "ts_pct", 0.640)
    object.__setattr__(stats, "game_score", 24.0)

    dto = PercentileRatingService.calculate_rating(
        player_id=2544,
        player_name="LeBron James",
        season=season,
        position="F",
        stats=stats,
        context=context,
    )

    assert dto.overall >= 98, f"Expected LeBron OVR >= 98, got {dto.overall}"
    assert dto.tier_label == "СУПЕРЗВЕЗДА"
    assert dto.era_badge == "🏀 СОВРЕМ."


def test_shaquille_oneal_1999_00_benchmark():
    """Shaquille O'Neal (1999-00, C, physical dominance): OVR >= 98."""
    season = "1999-00"
    context = _get_test_context(season)
    stats = PlayerSeasonStatsDTO(
        season=season,
        gp=79,
        pts_per_game=29.7,
        reb_per_game=13.6,
        oreb_per_game=4.3,
        dreb_per_game=9.4,
        ast_per_game=3.8,
        stl_per_game=0.5,
        blk_per_game=3.0,
        tov_per_game=2.8,
        fg_pct=0.574,
        ft_pct=0.524,
    )
    object.__setattr__(stats, "ts_pct", 0.578)
    object.__setattr__(stats, "game_score", 25.0)

    dto = PercentileRatingService.calculate_rating(
        player_id=406,
        player_name="Shaquille O'Neal",
        season=season,
        position="C",
        stats=stats,
        context=context,
    )

    assert dto.overall >= 98, f"Expected Shaq OVR >= 98, got {dto.overall}"
    assert dto.tier_label == "СУПЕРЗВЕЗДА"
    assert dto.era_badge == "🏀 СОВРЕМ."


def test_tim_duncan_2002_03_benchmark():
    """Tim Duncan (2002-03, F/C, system defense and rebounds): OVR >= 96."""
    season = "2002-03"
    context = _get_test_context(season)
    stats = PlayerSeasonStatsDTO(
        season=season,
        gp=81,
        pts_per_game=23.3,
        reb_per_game=12.9,
        oreb_per_game=3.2,
        dreb_per_game=9.7,
        ast_per_game=3.9,
        stl_per_game=0.7,
        blk_per_game=2.9,
        tov_per_game=3.1,
        fg_pct=0.513,
        ft_pct=0.710,
    )
    object.__setattr__(stats, "ts_pct", 0.564)
    object.__setattr__(stats, "game_score", 21.0)

    dto = PercentileRatingService.calculate_rating(
        player_id=1495,
        player_name="Tim Duncan",
        season=season,
        position="F",
        stats=stats,
        context=context,
    )

    assert dto.overall >= 96, f"Expected Duncan OVR >= 96, got {dto.overall}"
    assert dto.tier_label == "СУПЕРЗВЕЗДА"
    assert dto.era_badge == "🏀 СОВРЕМ."


def test_steve_nash_2005_06_benchmark():
    """Steve Nash (2005-06, G, pure playmaker without 30+ PPG): OVR >= 93."""
    season = "2005-06"
    context = _get_test_context(season)
    stats = PlayerSeasonStatsDTO(
        season=season,
        gp=79,
        pts_per_game=18.8,
        reb_per_game=4.2,
        oreb_per_game=0.6,
        dreb_per_game=3.6,
        ast_per_game=10.5,
        stl_per_game=0.8,
        blk_per_game=0.2,
        tov_per_game=3.5,
        fg_pct=0.512,
        ft_pct=0.921,
    )
    object.__setattr__(stats, "ts_pct", 0.632)
    object.__setattr__(stats, "game_score", 17.5)

    dto = PercentileRatingService.calculate_rating(
        player_id=959,
        player_name="Steve Nash",
        season=season,
        position="G",
        stats=stats,
        context=context,
    )

    assert dto.overall >= 93, f"Expected Nash OVR >= 93, got {dto.overall}"
    assert dto.tier_label == "СУПЕРЗВЕЗДА"
    assert dto.era_badge == "🏀 СОВРЕМ."


def test_michael_jordan_1995_96_benchmark():
    """Michael Jordan (1995-96, G): OVR >= 98, SCO >= 98, DEF >= 94."""
    season = "1995-96"
    context = _get_test_context(season)
    stats = PlayerSeasonStatsDTO(
        season=season,
        gp=82,
        pts_per_game=30.4,
        reb_per_game=6.6,
        oreb_per_game=1.8,
        dreb_per_game=4.8,
        ast_per_game=4.3,
        stl_per_game=2.2,
        blk_per_game=0.5,
        tov_per_game=2.4,
        fg_pct=0.495,
        ft_pct=0.834,
        plus_minus_per_game=10.2,
    )
    # Inject TS% and GmSc onto DTO
    object.__setattr__(stats, "ts_pct", 0.582)
    object.__setattr__(stats, "game_score", 23.4)

    dto = PercentileRatingService.calculate_rating(
        player_id=893,
        player_name="Michael Jordan",
        season=season,
        position="G",
        stats=stats,
        context=context,
    )

    assert dto.overall >= 98, f"Expected Jordan OVR >= 98, got {dto.overall}"
    assert dto.metrics.scoring >= 98, f"Expected Jordan SCO >= 98, got {dto.metrics.scoring}"
    assert dto.metrics.defense >= 94, f"Expected Jordan DEF >= 94, got {dto.metrics.defense}"
    assert dto.tier_label == "СУПЕРЗВЕЗДА"
    assert dto.era_badge == "🏀 СОВРЕМ."


def test_wilt_chamberlain_1961_62_benchmark():
    """Wilt Chamberlain (1961-62, C): OVR >= 98, SCO >= 98, REB >= 98."""
    season = "1961-62"
    context = _get_test_context(season)
    stats = PlayerSeasonStatsDTO(
        season=season,
        gp=80,
        pts_per_game=50.4,
        reb_per_game=25.7,
        ast_per_game=2.4,
        fg_pct=0.506,
        ft_pct=0.613,
    )
    object.__setattr__(stats, "game_score", 35.0)

    dto = PercentileRatingService.calculate_rating(
        player_id=76375,
        player_name="Wilt Chamberlain",
        season=season,
        position="C",
        stats=stats,
        context=context,
    )

    assert dto.overall >= 98, f"Expected Wilt OVR >= 98, got {dto.overall}"
    assert dto.metrics.scoring >= 98, f"Expected Wilt SCO >= 98, got {dto.metrics.scoring}"
    assert dto.metrics.rebounding >= 98, f"Expected Wilt REB >= 98, got {dto.metrics.rebounding}"
    assert dto.tier_label == "СУПЕРЗВЕЗДА"
    assert dto.era_badge == "📻 РЕТРО"


def test_george_mikan_1948_49_retro_era_benchmark():
    """George Mikan (1948-49, C, Retro Era): OVR >= 90."""
    season = "1948-49"
    context = _get_test_context(season)
    stats = PlayerSeasonStatsDTO(
        season=season,
        gp=60,
        pts_per_game=28.3,
        ast_per_game=2.7,
        fg_pct=0.416,
        ft_pct=0.772,
    )
    object.__setattr__(stats, "game_score", 16.0)

    dto = PercentileRatingService.calculate_rating(
        player_id=77598,
        player_name="George Mikan",
        season=season,
        position="C",
        stats=stats,
        context=context,
    )

    assert dto.overall >= 90, f"Expected Mikan OVR >= 90, got {dto.overall}"
    assert dto.era_badge == "📻 РЕТРО"


def test_nikola_jokic_2023_24_benchmark():
    """Nikola Jokic (2023-24, C): OVR >= 98, PLM >= 92, IMP >= 96."""
    season = "2023-24"
    context = _get_test_context(season)
    stats = PlayerSeasonStatsDTO(
        season=season,
        gp=79,
        pts_per_game=26.4,
        reb_per_game=12.4,
        oreb_per_game=2.9,
        dreb_per_game=9.5,
        ast_per_game=9.0,
        stl_per_game=1.4,
        blk_per_game=0.9,
        tov_per_game=3.0,
        fg_pct=0.583,
        ft_pct=0.817,
    )
    object.__setattr__(stats, "ts_pct", 0.650)
    object.__setattr__(stats, "game_score", 24.5)

    dto = PercentileRatingService.calculate_rating(
        player_id=203999,
        player_name="Nikola Jokic",
        season=season,
        position="C",
        stats=stats,
        context=context,
    )

    assert dto.overall >= 98, f"Expected Jokic OVR >= 98, got {dto.overall}"
    assert dto.metrics.playmaking >= 92, f"Expected Jokic PLM >= 92, got {dto.metrics.playmaking}"
    assert dto.metrics.impact >= 96, f"Expected Jokic IMP >= 96, got {dto.metrics.impact}"
    assert dto.tier_label == "СУПЕРЗВЕЗДА"
    assert dto.era_badge == "🏀 СОВРЕМ."


def test_victor_wembanyama_2023_24_benchmark():
    """Victor Wembanyama (2023-24, C): OVR >= 90 (90-93+ OVR)."""
    season = "2023-24"
    context = _get_test_context(season)
    stats = PlayerSeasonStatsDTO(
        season=season,
        gp=71,
        pts_per_game=21.4,
        reb_per_game=10.6,
        oreb_per_game=2.2,
        dreb_per_game=8.4,
        ast_per_game=3.9,
        stl_per_game=1.2,
        blk_per_game=3.6,
        tov_per_game=3.7,
        fg_pct=0.465,
        ft_pct=0.796,
    )
    object.__setattr__(stats, "ts_pct", 0.565)
    object.__setattr__(stats, "game_score", 17.5)

    dto = PercentileRatingService.calculate_rating(
        player_id=1641705,
        player_name="Victor Wembanyama",
        season=season,
        position="C",
        stats=stats,
        context=context,
    )

    assert dto.overall >= 90, f"Expected Wemby OVR >= 90, got {dto.overall}"
    assert dto.metrics.defense >= 95, f"Expected Wemby DEF >= 95, got {dto.metrics.defense}"
    assert dto.era_badge == "🏀 СОВРЕМ."


def test_average_league_player_benchmark():
    """Average league player (Z ~ 0) -> OVR in range 73..75."""
    season = "2023-24"
    context = _get_test_context(season)
    bm = context.advanced_payload["benchmarks"]
    # Exact average stats matching league benchmark means
    stats = PlayerSeasonStatsDTO(
        season=season,
        gp=70,
        pts_per_game=bm["pts"]["mean"],
        reb_per_game=bm["reb"]["mean"],
        oreb_per_game=bm["oreb"]["mean"],
        dreb_per_game=bm["dreb"]["mean"],
        ast_per_game=bm["ast"]["mean"],
        stl_per_game=0.4,
        blk_per_game=0.4,
        tov_per_game=bm["tov"]["mean"],
        fg_pct=bm["fg_pct"]["mean"],
        ft_pct=0.780,
    )
    object.__setattr__(stats, "ts_pct", bm["ts_pct"]["mean"])
    object.__setattr__(stats, "game_score", bm["game_score"]["mean"])

    dto = PercentileRatingService.calculate_rating(
        player_id=999999,
        player_name="League Average",
        season=season,
        position="F",
        stats=stats,
        context=context,
    )

    assert dto.overall in range(73, 76), f"Expected average player OVR in range(73, 76), got {dto.overall}"


def test_rotation_role_player_ovr_range():
    """Role player (GP >= 60, 6 PTS, 2 REB) -> OVR in range 68–76."""
    season = "2023-24"
    context = _get_test_context(season)
    stats = PlayerSeasonStatsDTO(
        season=season,
        gp=65,
        pts_per_game=6.0,
        reb_per_game=2.0,
        ast_per_game=1.5,
        stl_per_game=0.5,
        blk_per_game=0.3,
        tov_per_game=0.9,
        fg_pct=0.450,
        ft_pct=0.750,
    )
    object.__setattr__(stats, "ts_pct", 0.575)
    object.__setattr__(stats, "game_score", 5.5)

    dto = PercentileRatingService.calculate_rating(
        player_id=999999,
        player_name="Role Player",
        season=season,
        position="F",
        stats=stats,
        context=context,
    )

    assert 72 <= dto.overall <= 76, f"Expected role player OVR in 72..76, got {dto.overall}"
    assert dto.tier_label in ("РОТАЦИЯ", "РЕЗЕРВ", "СТАРТЕР")



def test_format_player_rating_card_width_and_purity():
    """Validate strict monospace width <= 28-30 chars and absence of plus/minus blocks."""
    metrics = SubMetricsDTO(scoring=99, playmaking=88, defense=96, rebounding=82, impact=99)
    dto = PlayerRatingDTO(
        player_id=893,
        player_name="Michael Jordan",
        season="1995-96",
        position="G",
        overall=98,
        metrics=metrics,
        era_badge="🏀 СОВРЕМ.",
        tier_label="СУПЕРЗВЕЗДА",
        games_played=82,
        qualification_met=True,
    )

    card = format_player_rating_card(dto)

    # 1. Must be enclosed in <pre> tags
    assert "<pre>" in card and "</pre>" in card

    # 2. Extract lines inside <pre> block
    pre_content = card.split("<pre>\n")[1].split("\n</pre>")[0]
    lines = pre_content.splitlines()

    for idx, line in enumerate(lines):
        # Strict assert <= 30 characters
        assert len(line) <= 30, f"Line {idx} '{line}' length is {len(line)}, expected <= 30"

    # 3. Purity: completely eliminate pluses and minuses text blocks
    card_lower = card.lower()
    assert "плюсы" not in card_lower
    assert "минусы" not in card_lower
    assert "сильные стороны" not in card_lower
    assert "слабые стороны" not in card_lower


@pytest.mark.asyncio
async def test_cache_service_rating_ttl_policy(monkeypatch):
    """Verify permanent caching for completed seasons and 12h TTL for active season 2026-27."""
    cache = CacheService()
    service = PercentileRatingService(cache_service=cache)

    from unittest.mock import AsyncMock
    repo = AsyncMock()
    repo.get_by_season.side_effect = lambda season: _get_test_context(season)
    service.context_repo = repo

    stats = PlayerSeasonStatsDTO(season="1995-96", gp=82, pts_per_game=30.4)
    # 1. Completed season -> ttl=None
    dto_historical = await service.get_player_rating(
        player_id=893,
        player_name="Michael Jordan",
        season="1995-96",
        position="G",
        stats=stats,
    )
    entry_hist = cache._cache.get("stats:player:893:rating:1995-96")
    assert entry_hist is not None
    assert entry_hist.expires_at is None  # Permanent cache

    # 2. Active season 2026-27 -> ttl=43200 (12 hours)
    stats_active = PlayerSeasonStatsDTO(season="2026-27", gp=5, pts_per_game=25.0)
    dto_active = await service.get_player_rating(
        player_id=2544,
        player_name="LeBron James",
        season="2026-27",
        position="F",
        stats=stats_active,
    )
    entry_active = cache._cache.get("stats:player:2544:rating:2026-27")
    assert entry_active is not None
    assert entry_active.expires_at is not None  # 12h TTL


def test_retro_scoring_no_hardcoded_rebounding_constants():
    """Verify pre-1950 rebounding is dynamic and not fixed to legacy 60-75 constants."""
    season = "1948-49"
    context = _get_test_context(season)

    # 1. Star Center on winning team (MNL: win_pct ~0.733, pt_diff ~+7.3)
    st_star = PlayerSeasonStatsDTO(season=season, gp=60, pts_per_game=28.3, team_abbreviation="MNL")
    dto_star = PercentileRatingService.calculate_rating(1, "Star C", season, "C", st_star, context)

    # 2. Bench Center on bottom team (PRO: win_pct ~0.200, pt_diff ~-10.0)
    st_bench = PlayerSeasonStatsDTO(season=season, gp=60, pts_per_game=4.0, team_abbreviation="PRO")
    dto_bench = PercentileRatingService.calculate_rating(2, "Bench C", season, "C", st_bench, context)

    # Rebound metric must dynamically separate elite performers from bench players
    assert dto_star.metrics.rebounding >= 95, f"Expected elite retro C REB >= 95, got {dto_star.metrics.rebounding}"
    assert dto_bench.metrics.rebounding <= 60, f"Expected bench retro C REB <= 60, got {dto_bench.metrics.rebounding}"
    assert dto_star.metrics.rebounding != dto_bench.metrics.rebounding


def test_retro_scoring_pre1973_defense_team_impact():
    """Verify pre-1973 defense dynamically factors team impact and player impact without foul penalties."""
    season = "1961-62"
    context = _get_test_context(season)

    # Elite defender on top defense (BOS: win_pct 0.75, +9.3 pt_diff)
    st_boston = PlayerSeasonStatsDTO(season=season, gp=80, pts_per_game=18.9, reb_per_game=23.6, team_abbreviation="BOS")
    dto_bos = PercentileRatingService.calculate_rating(101, "Boston Big", season, "C", st_boston, context)

    # Player on losing team (CHI/CHP: win_pct 0.225, -6.0 pt_diff)
    st_chp = PlayerSeasonStatsDTO(season=season, gp=80, pts_per_game=8.0, reb_per_game=5.0, team_abbreviation="CHP")
    dto_chp = PercentileRatingService.calculate_rating(102, "Losing C", season, "C", st_chp, context)

    assert dto_bos.metrics.defense >= 90, f"Expected elite team C DEF >= 90, got {dto_bos.metrics.defense}"
    assert dto_chp.metrics.defense <= 75, f"Expected weak team C DEF <= 75, got {dto_chp.metrics.defense}"
    assert dto_bos.overall > dto_chp.overall

