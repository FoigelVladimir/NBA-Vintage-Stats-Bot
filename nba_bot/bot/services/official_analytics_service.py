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
from bot.services.base_stats_provider import BaseStatsProvider
from bot.services.nba_api_adapter import NBAApiAdapter


class OfficialAnalyticsService:
    """Official NBA Stats Engine: calculates strictly verified league metrics without empirical scores."""

    def __init__(self, stats_provider: Optional[BaseStatsProvider] = None) -> None:
        """Initialize official analytics service with injected stats provider."""
        self.stats_provider = stats_provider or NBAApiAdapter()

    @classmethod
    def get_player_career_accolades(cls, player_id: int) -> PlayerAccoladesDTO:
        """Scan historical registries in memory (Zero I/O, O(1)) to aggregate player career accolades."""
        from bot.analytics.rules.all_defensive_history import ALL_DEFENSIVE_HISTORICAL_REGISTRY
        from bot.analytics.rules.all_nba_history import ALL_NBA_HISTORICAL_ROSTERS
        from bot.analytics.rules.all_rookie_history import ALL_ROOKIE_HISTORICAL_REGISTRY
        from bot.analytics.rules.all_star_history import ALL_STAR_HISTORICAL_REGISTRY
        from bot.analytics.rules.awards_history import AWARDS_HISTORICAL_REGISTRY
        from bot.analytics.rules.championships_history import get_player_championships
        from bot.utils.transliteration import normalize_diacritics

        # 1. Championships
        championships = get_player_championships(player_id)

        # 2. All-NBA teams
        all_nba_1st = 0
        all_nba_2nd = 0
        all_nba_3rd = 0
        for teams in ALL_NBA_HISTORICAL_ROSTERS.values():
            for team in teams:
                if any(p.player_id == player_id for p in team.players):
                    if team.team_number == 1:
                        all_nba_1st += 1
                    elif team.team_number == 2:
                        all_nba_2nd += 1
                    elif team.team_number == 3:
                        all_nba_3rd += 1

        # 3. All-Defensive teams
        all_def_1st = 0
        all_def_2nd = 0
        for def_team in ALL_DEFENSIVE_HISTORICAL_REGISTRY.values():
            if any(p.player_id == player_id for p in def_team.first_team):
                all_def_1st += 1
            if any(p.player_id == player_id for p in def_team.second_team):
                all_def_2nd += 1

        # 4. All-Rookie 1st team
        all_rookie_1st = any(
            any(p.player_id == player_id for p in rt.players)
            for rt in ALL_ROOKIE_HISTORICAL_REGISTRY.values()
        )

        # 5. All-Star Game appearances & ASG MVPs
        all_star_appearances = 0
        all_star_mvp_count = 0
        for asg in ALL_STAR_HISTORICAL_REGISTRY.values():
            in_asg = False
            if asg.rosters:
                for conf in asg.rosters.values():
                    if hasattr(conf, "all_players"):
                        p_list = conf.all_players
                    elif hasattr(conf, "starters"):
                        p_list = (conf.starters or []) + (conf.reserves or []) + (getattr(conf, "injury_replacements", None) or [])
                    elif isinstance(conf, list):
                        p_list = conf
                    else:
                        p_list = []
                    if any(getattr(p, "player_id", 0) == player_id for p in p_list):
                        in_asg = True
                        break
            if in_asg:
                all_star_appearances += 1
                summary = asg.to_summary_dto()
                if summary.mvp_player_id == player_id:
                    all_star_mvp_count += 1

        # 6. Individual Awards from AWARDS_HISTORICAL_REGISTRY
        player_names: set[str] = set()
        try:
            from nba_api.stats.static import players as nba_players
            info = nba_players.find_player_by_id(player_id)
            if info:
                fn = info["full_name"].strip()
                player_names.add(normalize_diacritics(fn.lower()))
                player_names.add(fn.lower())
        except Exception:
            pass

        # Check in memory registries if name not found yet
        if not player_names:
            for teams in ALL_NBA_HISTORICAL_ROSTERS.values():
                for team in teams:
                    for p in team.players:
                        if p.player_id == player_id and p.full_name:
                            player_names.add(normalize_diacritics(p.full_name.strip().lower()))
        if not player_names:
            for def_team in ALL_DEFENSIVE_HISTORICAL_REGISTRY.values():
                for p in def_team.first_team + def_team.second_team:
                    if p.player_id == player_id and p.full_name:
                        player_names.add(normalize_diacritics(p.full_name.strip().lower()))
        if not player_names:
            for rt in ALL_ROOKIE_HISTORICAL_REGISTRY.values():
                for p in rt.players:
                    if p.player_id == player_id and p.full_name:
                        player_names.add(normalize_diacritics(p.full_name.strip().lower()))

        mvp_count = 0
        finals_mvp_count = 0
        dpoy_count = 0
        roty_year = None
        sixth_man_count = 0
        mip_year = None
        clutch_poy_count = 0

        def _name_matches(award_val: Optional[str]) -> bool:
            if not award_val:
                return False
            clean_award = normalize_diacritics(award_val.strip().lower())
            recipients = [p.strip() for p in clean_award.replace("&", ",").replace("/", ",").split(",")]
            for r in recipients:
                for name in player_names:
                    if r == name or r.startswith(name + " ") or r.startswith(name + "("):
                        return True
            return False

        if player_names:
            for season, aw in AWARDS_HISTORICAL_REGISTRY.items():
                if _name_matches(aw.mvp):
                    mvp_count += 1
                if _name_matches(aw.finals_mvp):
                    finals_mvp_count += 1
                if _name_matches(aw.dpoy):
                    dpoy_count += 1
                if _name_matches(aw.roty):
                    if "-" in season:
                        y2 = season.split("-")[1]
                        prefix = season.split("-")[0][:2]
                        roty_year = prefix + y2 if len(y2) == 2 else y2
                    else:
                        roty_year = season
                if _name_matches(aw.sixth_man):
                    sixth_man_count += 1
                if _name_matches(aw.mip):
                    if "-" in season:
                        y2 = season.split("-")[1]
                        prefix = season.split("-")[0][:2]
                        mip_year = prefix + y2 if len(y2) == 2 else y2
                    else:
                        mip_year = season
                if _name_matches(aw.clutch_poy):
                    clutch_poy_count += 1

        return PlayerAccoladesDTO(
            championships=championships,
            mvp_count=mvp_count,
            finals_mvp_count=finals_mvp_count,
            dpoy_count=dpoy_count,
            roty_year=roty_year,
            sixth_man_count=sixth_man_count,
            mip_year=mip_year,
            clutch_poy_count=clutch_poy_count,
            all_nba_1st=all_nba_1st,
            all_nba_2nd=all_nba_2nd,
            all_nba_3rd=all_nba_3rd,
            all_def_1st=all_def_1st,
            all_def_2nd=all_def_2nd,
            all_rookie_1st=all_rookie_1st,
            all_star_appearances=all_star_appearances,
            all_star_mvp_count=all_star_mvp_count,
        )

    async def calculate_official_metrics(
        self,
        player_id: int,
        season: Optional[str] = None,
    ) -> OfficialMetricsDTO:
        """Calculate official NBA metrics (Game Score, TS%, eFG%, AST/TOV, 3PAr, FTr, Stocks)."""
        season_stats = await self.stats_provider.get_current_season_stats(player_id)
        try:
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

            try:
                adv = await self.stats_provider.get_advanced_stats(pid)
            except Exception:
                adv = None

            team_name_map = {
                "Warriors": "GSW",
                "Lakers": "LAL",
                "Mavericks": "DAL",
                "Bulls": "CHI",
                "Pistons": "DET",
            }

            c_gp: Optional[int] = None
            c_pts: Optional[int] = None
            c_reb: Optional[int] = None
            c_ast: Optional[int] = None

            if actual_mode == "career":
                career = await self.stats_provider.get_career_stats(pid)
                pts = float(getattr(career, "pts_per_game", 0.0))
                reb = float(getattr(career, "reb_per_game", 0.0))
                ast = float(getattr(career, "ast_per_game", 0.0))
                stl = float(getattr(career, "stl_per_game", 0.0))
                blk = float(getattr(career, "blk_per_game", 0.0))
                fg_pct = float(getattr(career, "fg_pct", 0.0))
                fg3_pct = float(getattr(career, "fg3_pct", 0.0))
                ft_pct = float(getattr(career, "ft_pct", 0.0))
                min_pg = float(getattr(career, "min_per_game", 0.0))
                tov = 0.0
                season_label = "Career"
                raw_team = getattr(bio, "team_name", "NBA") or "NBA"
                team_abbr = team_name_map.get(raw_team, raw_team)

                # Career Totals extraction
                c_gp = int(getattr(career, "gp_total", 0) or 0) or None
                c_pts_raw = getattr(career, "pts_total", None)
                c_pts = int(round(float(c_pts_raw))) if c_pts_raw is not None and float(c_pts_raw) > 0 else None
                c_reb_raw = getattr(career, "reb_total", None)
                c_reb = int(round(float(c_reb_raw))) if c_reb_raw is not None and float(c_reb_raw) > 0 else None
                c_ast_raw = getattr(career, "ast_total", None)
                c_ast = int(round(float(c_ast_raw))) if c_ast_raw is not None and float(c_ast_raw) > 0 else None

                # Fallback to local SQLite player table if career totals are missing or 0
                if not c_gp:
                    local_p = None
                    if hasattr(self.stats_provider, "_get_local_player_row"):
                        local_p = self.stats_provider._get_local_player_row(pid)
                    if not local_p:
                        try:
                            from bot.database.connection import get_db_connection
                            conn = get_db_connection()
                            row = conn.execute(
                                "SELECT gp_career, pts_career, reb_career, ast_career FROM players WHERE player_id = ?",
                                (pid,),
                            ).fetchone()
                            if row:
                                local_p = dict(row)
                            conn.close()
                        except Exception:
                            pass
                    if local_p:
                        c_gp = int(local_p.get("gp_career") or 0) or c_gp
                        c_pts = int(round(float(local_p.get("pts_career") or 0))) or c_pts
                        c_reb = int(round(float(local_p.get("reb_career") or 0))) or c_reb
                        c_ast = int(round(float(local_p.get("ast_career") or 0))) or c_ast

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

                metrics = FeatureExtractor.extract_official_metrics(
                    season_stats=dummy_stats,
                    advanced_stats=adv,
                )

                # EraGuard: check if historical career (draft year before 1996)
                draft_str = getattr(bio, "draft", "") or ""
                draft_year = 2000
                if draft_str:
                    parts = draft_str.split()
                    if parts and parts[0].isdigit():
                        draft_year = int(parts[0])
                if not getattr(bio, "is_active", True) and draft_year < 1996 and draft_year > 1940:
                    pm_val = None
                    on_off_val = None
                else:
                    pm_val = getattr(adv, "plus_minus_per_game", None) if adv else None
                    on_off_val = (getattr(adv, "on_off_differential", None) or getattr(adv, "on_court_diff", None)) if adv else None

                usg_val = getattr(adv, "usg_pct", None) if adv else None
                if usg_val is None and adv and getattr(adv, "true_usage", 0.0) > 0:
                    usg_val = getattr(adv, "true_usage", None)
                if usg_val is None and metrics.usage_pct is not None:
                    usg_val = metrics.usage_pct

            else:
                s_label = target_season or season
                if s_label:
                    try:
                        stats = await self.stats_provider.get_season_detail(pid, s_label)
                    except Exception:
                        stats = await self.stats_provider.get_current_season_stats(pid)
                else:
                    stats = await self.stats_provider.get_current_season_stats(pid)

                metrics = FeatureExtractor.extract_official_metrics(
                    season_stats=stats,
                    advanced_stats=adv,
                )

                pts = float(getattr(stats, "pts_per_game", 0.0))
                reb = float(getattr(stats, "reb_per_game", 0.0))
                ast = float(getattr(stats, "ast_per_game", 0.0))
                stl = float(getattr(stats, "stl_per_game", 0.0))
                blk = float(getattr(stats, "blk_per_game", 0.0))
                tov = float(getattr(stats, "tov_per_game", 0.0))
                fg_pct = float(getattr(stats, "fg_pct", 0.0))
                fg3_pct = float(getattr(stats, "fg3_pct", 0.0))
                ft_pct = float(getattr(stats, "ft_pct", 0.0))
                season_label = s_label or getattr(stats, "season", "2024-25")
                team_abbr = getattr(stats, "team_abbreviation", "TOT") or "TOT"

                # EraGuard: check season start year
                start_year = EraRegistry.parse_start_year(season_label)
                if start_year < 1996:
                    pm_val = None
                    on_off_val = None
                else:
                    pm_val = getattr(stats, "plus_minus_per_game", None)
                    if pm_val is None and adv:
                        pm_val = getattr(adv, "plus_minus_per_game", None)
                    on_off_val = getattr(adv, "on_off_differential", None) if adv else None
                    if on_off_val is None and adv and getattr(adv, "on_court_diff", 0.0):
                        on_off_val = getattr(adv, "on_court_diff", None)

                usg_val = getattr(adv, "usg_pct", None) if adv else None
                if usg_val is None and adv and getattr(adv, "true_usage", 0.0) > 0:
                    usg_val = getattr(adv, "true_usage", None)
                if usg_val is None and metrics.usage_pct is not None:
                    usg_val = metrics.usage_pct

            return PlayerCompareItemDTO(
                player_id=pid,
                player_name=p_name,
                team_abbreviation=team_abbr,
                position=getattr(bio, "position", "N/A") or "N/A",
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
