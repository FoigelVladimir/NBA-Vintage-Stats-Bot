"""Service for calculating official NBA metrics and assembling feature vectors without heuristics."""
import asyncio
from typing import Literal, Optional

from bot.analytics.feature_extractor import FeatureExtractor
from bot.analytics.rules.era_registry import EraRegistry
from bot.schemas.compare import HeadToHeadCompareDTO, PlayerCompareItemDTO
from bot.schemas.ml_features import (
    AIAnalyticsPayloadDTO,
    OfficialMetricsDTO,
    PlayerFeatureVectorDTO,
)
from bot.schemas.player import PlayerAccoladesDTO
from bot.schemas.stats import PlayerSeasonStatsDTO
from bot.services.base_stats_provider import BaseStatsProvider, StatsServiceUnavailableError
from bot.services.local_stats_provider import LocalStatsProvider


class OfficialAnalyticsService:
    """Official NBA Stats Engine: calculates strictly verified league metrics without empirical scores."""

    def __init__(self, stats_provider: Optional[BaseStatsProvider] = None) -> None:
        """Initialize official analytics service with injected stats provider."""
        self.stats_provider = stats_provider or LocalStatsProvider()

    @classmethod
    def get_player_career_accolades(cls, player_id: int) -> PlayerAccoladesDTO:
        """Return accolades held in the primary DB; uncovered archive fields stay empty."""
        from bot.analytics.rules.championships_history import get_player_championships

        from bot.database.primary_history import rows
        honors=rows('SELECT award_type,team_num FROM historical_honors_rosters WHERE player_id=?',(player_id,))
        awards=rows('SELECT award,season FROM historical_season_awards WHERE player_id=?',(player_id,))
        awards += rows("SELECT event AS award,season FROM archive_event_awards WHERE player_id=? AND event IN ('mvp','dpoy','roy','smoy','mip','clutch_poy')",(player_id,))
        awards=[dict(award=award,season=season) for award,season in {(r['award'],r['season']) for r in awards}]
        values={'championships':get_player_championships(player_id)}
        finals=rows("SELECT season FROM archive_event_awards WHERE event='finals_mvp' AND player_id=?",(player_id,))
        if finals: values['finals_mvp_count']=len(finals)
        star_awards=rows("SELECT DISTINCT season FROM archive_event_awards WHERE event='all_star_mvp' AND player_id=?",(player_id,))
        if star_awards: values['all_star_mvp_count']=len(star_awards)
        selections=rows('SELECT DISTINCT season FROM archive_all_star_selections WHERE player_id=?',(player_id,))
        if selections: values['all_star_selections']=len(selections)
        for name,award in [('mvp_count','mvp'),('dpoy_count','dpoy'),('sixth_man_count','smoy'),('clutch_poy_count','clutch_poy')]:
            count=sum(r['award']==award for r in awards)
            if count: values[name]=count
        for name,award in [('roty_year','roy'),('mip_year','mip')]:
            periods=[r['season'] for r in awards if r['award']==award]
            if periods: values[name]='/'.join(periods)
        for prefix,award,teams in [('all_nba','all_nba',[1,2,3]),('all_def','all_defensive',[1,2])]:
            for number in teams:
                count=sum(r['award_type']==award and r['team_num']==number for r in honors)
                if count: values[f'{prefix}_{number}'+{1:'st',2:'nd',3:'rd'}[number]]=count
        if any(r['award_type']=='all_rookie' and r['team_num']==1 for r in honors): values['all_rookie_1st']=True
        return PlayerAccoladesDTO(**values)

    async def calculate_official_metrics(
        self,
        player_id: int,
        season: Optional[str] = None,
    ) -> OfficialMetricsDTO:
        """Calculate official NBA metrics (Game Score, TS%, eFG%, AST/TOV, 3PAr, FTr, Stocks)."""
        season_stats = await self.stats_provider.get_season_detail(player_id,season) if season else await self.stats_provider.get_current_season_stats(player_id)
        try:
            if season:
                from bot.database.archive_read_repository import get_player_archive_advanced
                advanced_stats = get_player_archive_advanced(player_id,season)
            else:
                advanced_stats = await self.stats_provider.get_advanced_stats(player_id)
        except Exception:
            advanced_stats = None

        return FeatureExtractor.extract_official_metrics(
            season_stats=season_stats,
            advanced_stats=advanced_stats,
        )

    async def assemble_feature_vector(
        self,
        player_id: int,
        season: Optional[str] = None,
    ) -> PlayerFeatureVectorDTO:
        """Assemble complete official PlayerFeatureVectorDTO ready for ML dataset storage."""
        bio = await self.stats_provider.get_player_bio(player_id)
        season_stats = await self.stats_provider.get_current_season_stats(player_id)
        try:
            advanced_stats = await self.stats_provider.get_advanced_stats(player_id)
        except Exception:
            advanced_stats = None

        player_name = getattr(bio, "full_name", getattr(bio, "name", "Player"))
        season_label = season or getattr(season_stats, "season", getattr(season_stats, "season_id", "2024-25"))

        return FeatureExtractor.assemble_vector(
            player_id=player_id,
            player_name=player_name,
            season=season_label,
            position=bio.position or "N/A",
            season_stats=season_stats,
            advanced_stats=advanced_stats,
            pace=100.0,
            team_win_pct=0.500,
        )

    async def build_compare_payload(
        self,
        player1_id: int,
        player2_id: int,
        season: Optional[str] = None,
        compare_mode: Optional[Literal["career", "season"]] = None,
        season1: Optional[str] = None,
        season2: Optional[str] = None,
    ) -> HeadToHeadCompareDTO:
        """Build Head-to-Head comparison payload between two NBA players."""
        if compare_mode:
            actual_mode: Literal["career", "season"] = compare_mode
        elif season or season1 or season2:
            actual_mode = "season"
        else:
            actual_mode = "season"

        async def _fetch_player_item(pid: int, target_season: Optional[str]) -> PlayerCompareItemDTO:
            bio = await self.stats_provider.get_player_bio(pid)
            p_name = getattr(bio, "full_name", getattr(bio, "name", f"Player #{pid}"))

            adv = None
            stats = None
            if actual_mode != "career" and not (isinstance(self.stats_provider, LocalStatsProvider) and target_season):
                try:
                    adv = await self.stats_provider.get_advanced_stats(pid)
                except Exception:
                    pass

            c_gp: Optional[int] = None
            c_pts: Optional[int] = None
            c_reb: Optional[int] = None
            c_ast: Optional[int] = None

            if actual_mode == "career":
                career = await self.stats_provider.get_career_stats(pid)
                if career is None:
                    raise StatsServiceUnavailableError("Нет данных о карьере игрока в новой базе.")
                pts = float(getattr(career, "pts_per_game", 0.0))
                reb = float(getattr(career, "reb_per_game", 0.0))
                ast = float(getattr(career, "ast_per_game", 0.0))
                stl = getattr(career, "stl_per_game", None)
                blk = getattr(career, "blk_per_game", None)
                fg_pct = getattr(career, "fg_pct", None)
                fg3_pct = getattr(career, "fg3_pct", None)
                ft_pct = getattr(career, "ft_pct", None)
                min_pg = getattr(career, "min_per_game", None)
                tov = None
                adv = adv if adv is not None and adv.season == "Career" else None
                if isinstance(self.stats_provider, LocalStatsProvider):
                    adv = await self.stats_provider.get_advanced_stats(pid, season='Career')
                season_label = "Career"
                raw_team = getattr(bio, "team_name", "NBA") or "NBA"
                team_abbr = raw_team

                # Career Totals extraction
                c_gp = int(getattr(career, "gp_total", 0) or 0) or None
                c_pts_raw = getattr(career, "pts_total", None)
                c_pts = int(round(float(c_pts_raw))) if c_pts_raw is not None and float(c_pts_raw) > 0 else None
                c_reb_raw = getattr(career, "reb_total", None)
                c_reb = int(round(float(c_reb_raw))) if c_reb_raw is not None and float(c_reb_raw) > 0 else None
                c_ast_raw = getattr(career, "ast_total", None)
                c_ast = int(round(float(c_ast_raw))) if c_ast_raw is not None and float(c_ast_raw) > 0 else None

                dummy_stats = PlayerSeasonStatsDTO(
                    season="Career",
                    gp=career.gp_total,
                    min_per_game=min_pg,
                    pts_per_game=pts,
                    reb_per_game=reb,
                    ast_per_game=ast,
                    stl_per_game=stl,
                    blk_per_game=blk,
                    tov_per_game=tov,
                    fg_pct=fg_pct,
                    fg3_pct=fg3_pct,
                    ft_pct=ft_pct,
                )

                metric_inputs = dummy_stats
                if isinstance(self.stats_provider, LocalStatsProvider):
                    from bot.database.archive_read_repository import get_player_career_metric_inputs
                    metric_inputs = await asyncio.to_thread(get_player_career_metric_inputs, pid)
                    tov = metric_inputs.tov_per_game if metric_inputs else None
                metrics = FeatureExtractor.extract_available_metrics(metric_inputs, adv)

                # EraGuard: check if historical career (draft year before 1996)
                draft_str = getattr(bio, "draft", "") or ""
                draft_year = 2000
                if draft_str:
                    parts = draft_str.split()
                    if parts and parts[0].isdigit():
                        draft_year = int(parts[0])
                if not getattr(adv, "impact_coverage_note", None) and not getattr(bio, "is_active", True) and draft_year < 1996 and draft_year > 1940:
                    pm_val = None
                    on_off_val = None
                else:
                    pm_val = getattr(adv, "plus_minus_per_game", None) if adv else None
                    on_off_val = getattr(adv, "on_off_differential", None) if adv else None

                usg_val = metrics.usage_pct

            else:
                s_label = target_season or season
                if s_label:
                    stats = await self.stats_provider.get_season_detail(pid, s_label)
                    if stats is None or stats.season != s_label:
                        raise StatsServiceUnavailableError("Данные выбранного сезона недоступны.")
                else:
                    stats = await self.stats_provider.get_current_season_stats(pid)
                if isinstance(self.stats_provider, LocalStatsProvider) and stats is not None:
                    from bot.database.archive_read_repository import get_player_archive_advanced
                    archived_adv = await asyncio.to_thread(get_player_archive_advanced, pid, stats.season)
                    if archived_adv is not None:
                        adv = archived_adv

                metrics = FeatureExtractor.extract_available_metrics(
                    season_stats=stats,
                    advanced_stats=adv,
                )

                pts = stats.pts_per_game
                reb = stats.reb_per_game
                ast = stats.ast_per_game
                stl = stats.stl_per_game
                blk = stats.blk_per_game
                tov = stats.tov_per_game
                fg_pct = stats.fg_pct
                fg3_pct = stats.fg3_pct
                ft_pct = stats.ft_pct
                season_label = s_label or getattr(stats, "season", "2024-25")
                team_abbr = getattr(stats, "team_abbreviation", "TOT") or "TOT"

                # EraGuard: check season start year
                start_year = EraRegistry.parse_start_year(season_label)
                if start_year < 1996:
                    pm_val = None
                    on_off_val = None
                else:
                    pm_val = metrics.plus_minus_per_game
                    on_off_val = metrics.on_off_differential

                usg_val = metrics.usage_pct

            return PlayerCompareItemDTO(
                player_id=pid,
                player_name=p_name,
                team_abbreviation=team_abbr,
                position=(getattr(stats, 'season_position', None) or '—') if actual_mode=='season' else (getattr(bio, "position", "N/A") or "N/A"),
                season=season_label,
                pts=pts,
                reb=reb,
                ast=ast,
                stl=stl,
                blk=blk,
                tov=tov,
                fg_pct=fg_pct,
                fg3_pct=fg3_pct,
                ft_pct=ft_pct,
                career_gp=c_gp,
                career_pts=c_pts,
                career_reb=c_reb,
                career_ast=c_ast,
                official_metrics=metrics,
                usage_pct=usg_val,
                plus_minus=pm_val,
                on_off_diff=on_off_val,
                impact_coverage_note=getattr(adv, 'impact_coverage_note', None),
                impact_complete=getattr(adv, 'impact_complete', None),
                benchmarks=getattr(adv, 'benchmarks', {}) or getattr(stats, 'benchmarks', {}),
                season_position=getattr(adv, 'season_position', None) or getattr(stats, 'season_position', None),
            )

        p1_season = season1 or season
        p2_season = season2 or season

        p1_item, p2_item = await asyncio.gather(
            _fetch_player_item(player1_id, p1_season),
            _fetch_player_item(player2_id, p2_season),
        )

        season_label = season or p1_item.season
        ai_verdict = AIAnalyticsPayloadDTO(
            player_id=player1_id,
            season=season_label,
            is_ai_available=False,
        )

        return HeadToHeadCompareDTO(
            player_1=p1_item,
            player_2=p2_item,
            llm_ai_verdict=ai_verdict,
            compare_mode=actual_mode,
        )
