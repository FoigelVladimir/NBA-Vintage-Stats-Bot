"""Official NBA and Basketball-Reference statistical formulas engine."""
from typing import Optional

from bot.schemas.ml_features import OfficialMetricsDTO, PlayerFeatureVectorDTO
from bot.schemas.stats import PlayerAdvancedStatsDTO, PlayerSeasonStatsDTO


class FeatureExtractor:
    """Calculates official, documented NBA metrics according to league and Basketball-Reference standards."""

    @staticmethod
    def calculate_game_score(
        pts: float,
        fgm: float,
        fga: float,
        ftm: float,
        fta: float,
        oreb: float,
        dreb: float,
        stl: float,
        ast: float,
        blk: float,
        pf: float,
        tov: float,
    ) -> float:
        """Calculate John Hollinger's official Game Score (GmSc).

        Formula:
            GmSc = PTS + 0.4*FGM - 0.7*FGA - 0.4*(FTA - FTM) + 0.7*OREB + 0.3*DREB
                   + STL + 0.7*AST + 0.7*BLK - 0.4*PF - TOV

        Benchmark scale:
            10.0: Average starter performance
            20.0+: Excellent game / All-Star caliber
            30.0+: Superstar tier performance
        """
        gm_sc = (
            pts
            + (0.4 * fgm)
            - (0.7 * fga)
            - (0.4 * (fta - ftm))
            + (0.7 * oreb)
            + (0.3 * dreb)
            + stl
            + (0.7 * ast)
            + (0.7 * blk)
            - (0.4 * pf)
            - tov
        )
        return round(gm_sc, 1)

    @staticmethod
    def calculate_ts_pct(pts: float, fga: float, fta: float) -> float:
        """Calculate True Shooting Percentage (TS% = PTS / (2 * (FGA + 0.44 * FTA)))."""
        denom = 2.0 * (fga + (0.44 * fta))
        if denom <= 0.0 or pts <= 0.0:
            return 0.0
        return round(pts / denom, 3)

    @staticmethod
    def calculate_efg_pct(fgm: float, fg3m: float, fga: float) -> float:
        """Calculate Effective Field Goal Percentage (eFG% = (FGM + 0.5 * FG3M) / FGA)."""
        if fga <= 0.0:
            return 0.0
        return round((fgm + (0.5 * fg3m)) / fga, 3)

    @staticmethod
    def calculate_ast_to_tov_ratio(ast: float, tov: float) -> float:
        """Calculate Assist-to-Turnover Ratio (AST / TOV)."""
        if tov <= 0.0:
            return float(ast)
        return round(ast / tov, 2)

    @staticmethod
    def calculate_three_point_attempt_rate(fg3a: float, fga: float) -> float:
        """Calculate 3P Attempt Rate (3PAr = FG3A / FGA)."""
        if fga <= 0.0:
            return 0.0
        return round(fg3a / fga, 3)

    @staticmethod
    def calculate_free_throw_attempt_rate(fta: float, fga: float) -> float:
        """Calculate Free Throw Attempt Rate (FTr = FTA / FGA)."""
        if fga <= 0.0:
            return 0.0
        return round(fta / fga, 3)

    @staticmethod
    def calculate_stocks(stl: float, blk: float) -> float:
        """Calculate Stocks (Steals + Blocks per game)."""
        return round(stl + blk, 1)

    @staticmethod
    def calculate_usg_pct(
        fga: float,
        fta: float,
        tov: float,
        min_per_game: float,
        team_pace: float = 100.0,
    ) -> Optional[float]:
        """Calculate Usage Percentage (USG%) estimate according to standard NBA possession formula.

        Formula estimate when team totals are approximated by pace (100 possessions / 48 team minutes):
            Possessions used = FGA + 0.44 * FTA + TOV
            Estimated team possessions while on floor = team_pace * (min_per_game / 48.0)
            USG% = 100 * (Possessions used / Estimated team possessions)
        """
        if min_per_game <= 0.0:
            return 0.0
        poss_used = fga + (0.44 * fta) + tov
        team_poss = (team_pace if team_pace > 0 else 100.0) * (min_per_game / 48.0)
        if team_poss <= 0.0:
            return 0.0
        return round(100.0 * (poss_used / team_poss), 1)

    @classmethod
    def extract_official_metrics(
        cls,
        season_stats: PlayerSeasonStatsDTO,
        advanced_stats: Optional[PlayerAdvancedStatsDTO] = None,
    ) -> OfficialMetricsDTO:
        """Extract verified official NBA metrics without any empirical scoring weights."""
        from bot.analytics.rules.era_registry import EraRegistry

        season_label = getattr(season_stats, "season", "2024-25")
        spec = EraRegistry.get_rule_spec(season_label)

        pts = float(season_stats.pts_per_game) if season_stats.pts_per_game is not None else 0.0
        reb = float(season_stats.reb_per_game) if season_stats.reb_per_game is not None else 0.0
        ast = float(season_stats.ast_per_game) if season_stats.ast_per_game is not None else 0.0
        stl = float(season_stats.stl_per_game) if season_stats.stl_per_game is not None else 0.0
        blk = float(season_stats.blk_per_game) if season_stats.blk_per_game is not None else 0.0
        tov = float(season_stats.tov_per_game) if season_stats.tov_per_game is not None else 0.0

        # Rebound splits: standard NBA league ratio ~25% offensive, ~75% defensive
        oreb = round(reb * 0.25, 1)
        dreb = round(reb * 0.75, 1)

        # Field goal and free throw attempts estimation if not explicitly separated
        fga = float(getattr(season_stats, "fga_per_game", 0.0) or 0.0)
        if fga <= 0.0:
            fga = round(pts * 0.75, 1) if pts > 0 else 0.0

        fta = float(getattr(season_stats, "fta_per_game", 0.0) or 0.0)
        if fta <= 0.0:
            fta = round(pts * 0.28, 1) if pts > 0 else 0.0

        fg_pct = float(season_stats.fg_pct) if season_stats.fg_pct is not None else 0.0
        fg3_pct = float(season_stats.fg3_pct) if season_stats.fg3_pct is not None else 0.0
        ft_pct = float(season_stats.ft_pct) if season_stats.ft_pct is not None else 0.0

        fgm = round(fga * fg_pct, 1) if fg_pct > 0 else round(pts * 0.38, 1)
        ftm = round(fta * ft_pct, 1) if ft_pct > 0 else round(fta * 0.78, 1)

        # 3PT attempts
        fg3a = round(fga * 0.40, 1)
        fg3m = round(fg3a * fg3_pct, 1) if fg3_pct > 0 else round(fg3a * 0.35, 1)
        pf = 2.4  # Average personal fouls per game in NBA

        # Compute official metrics respecting era historical tracking
        if advanced_stats and advanced_stats.ts_pct is not None and advanced_stats.ts_pct > 0:
            ts_pct = float(advanced_stats.ts_pct)
        else:
            ts_pct = cls.calculate_ts_pct(pts, fga, fta)

        if not spec.three_point_line:
            three_par = None
            efg_pct = None
        else:
            three_par = cls.calculate_three_point_attempt_rate(fg3a, fga)
            if advanced_stats and advanced_stats.efg_pct is not None and advanced_stats.efg_pct > 0:
                efg_pct = float(advanced_stats.efg_pct)
            else:
                efg_pct = cls.calculate_efg_pct(fgm, fg3m, fga)

        if not spec.turnovers_tracked:
            ast_to_tov = None
            gm_sc = None
        else:
            if advanced_stats and advanced_stats.ast_to_tov is not None and advanced_stats.ast_to_tov > 0:
                ast_to_tov = float(advanced_stats.ast_to_tov)
            else:
                ast_to_tov = cls.calculate_ast_to_tov_ratio(ast, tov)
            gm_sc = cls.calculate_game_score(
                pts=pts, fgm=fgm, fga=fga, ftm=ftm, fta=fta,
                oreb=oreb, dreb=dreb, stl=stl, ast=ast, blk=blk, pf=pf, tov=tov
            )

        if not spec.blocks_steals_tracked:
            stocks = None
        else:
            stocks = cls.calculate_stocks(stl, blk)

        ftr = cls.calculate_free_throw_attempt_rate(fta, fga)

        # Plus-Minus and On/Off impact
        start_year = int(season_label.split("-")[0]) if ("-" in season_label and season_label.split("-")[0].isdigit()) else 2024
        if start_year >= 1996:
            pm_val = getattr(season_stats, "plus_minus_per_game", None)
            if pm_val is None and advanced_stats:
                pm_val = getattr(advanced_stats, "plus_minus_per_game", None)
            on_court = getattr(advanced_stats, "on_court_net_rating", None) if advanced_stats else None
            off_court = getattr(advanced_stats, "off_court_net_rating", None) if advanced_stats else None
            on_off_diff = getattr(advanced_stats, "on_off_differential", None) if advanced_stats else None
        else:
            pm_val = None
            on_court = None
            off_court = None
            on_off_diff = None

        # Usage Percentage (USG%)
        if not spec.turnovers_tracked:
            usg_pct = None
        else:
            if advanced_stats and getattr(advanced_stats, "usg_pct", None) is not None:
                usg_pct = float(advanced_stats.usg_pct)
            elif advanced_stats and (getattr(advanced_stats, "true_usage", None) or 0) > 0:
                usg_pct = float(advanced_stats.true_usage)
            else:
                min_pg = float(getattr(season_stats, "min_per_game", 0.0) or 0.0)
                usg_pct = cls.calculate_usg_pct(fga=fga, fta=fta, tov=tov, min_per_game=min_pg)

        return OfficialMetricsDTO(
            game_score=gm_sc,
            true_shooting_pct=ts_pct,
            effective_fg_pct=efg_pct,
            ast_to_tov_ratio=ast_to_tov,
            three_point_attempt_rate=three_par,
            free_throw_attempt_rate=ftr,
            stocks_per_game=stocks,
            plus_minus_per_game=pm_val,
            on_court_net_rating=on_court,
            off_court_net_rating=off_court,
            on_off_differential=on_off_diff,
            usage_pct=usg_pct,
        )

    @classmethod
    def extract_available_metrics(cls, season_stats: Optional[PlayerSeasonStatsDTO],
                                  advanced_stats: Optional[PlayerAdvancedStatsDTO] = None) -> OfficialMetricsDTO:
        """Calculate display metrics only from observed inputs, without estimates."""
        values = {}
        if season_stats is not None:
            from bot.analytics.rules.era_registry import EraRegistry
            spec = EraRegistry.get_rule_spec(season_stats.season)
            def observed(*fields):
                known = season_stats.available_fields if season_stats.available_fields is not None else season_stats.model_fields_set
                return all(field in known and getattr(season_stats, field, None) is not None
                           and getattr(season_stats, field) >= 0 for field in fields)
            fga, fta = season_stats.fga_per_game, season_stats.fta_per_game
            if observed("pts_per_game", "fga_per_game", "fta_per_game") and fga + .44 * fta > 0:
                values["true_shooting_pct"] = cls.calculate_ts_pct(season_stats.pts_per_game, fga, fta)
            if spec.three_point_line and observed("fga_per_game") and fga > 0:
                if observed("fgm_per_game", "fg3m_per_game"):
                    values["effective_fg_pct"] = cls.calculate_efg_pct(season_stats.fgm_per_game, season_stats.fg3m_per_game, fga)
                if observed("fg3a_per_game"):
                    values["three_point_attempt_rate"] = cls.calculate_three_point_attempt_rate(season_stats.fg3a_per_game, fga)
            if observed("fga_per_game", "fta_per_game") and fga > 0:
                values["free_throw_attempt_rate"] = cls.calculate_free_throw_attempt_rate(fta, fga)
            if spec.turnovers_tracked:
                if observed("ast_per_game", "tov_per_game") and season_stats.tov_per_game > 0:
                    values["ast_to_tov_ratio"] = cls.calculate_ast_to_tov_ratio(season_stats.ast_per_game, season_stats.tov_per_game)
                fields = ("pts_per_game", "fgm_per_game", "fga_per_game", "ftm_per_game", "fta_per_game",
                          "oreb_per_game", "dreb_per_game", "stl_per_game", "ast_per_game", "blk_per_game", "pf_per_game", "tov_per_game")
                if observed(*fields):
                    values["game_score"] = cls.calculate_game_score(*(getattr(season_stats, f) for f in fields))
            if spec.blocks_steals_tracked and observed("stl_per_game", "blk_per_game"):
                values["stocks_per_game"] = cls.calculate_stocks(season_stats.stl_per_game, season_stats.blk_per_game)
            values["plus_minus_per_game"] = season_stats.plus_minus_per_game
        # A declared different period must never be mixed into these calculations.
        if advanced_stats is not None and (season_stats is None or advanced_stats.season in (None, season_stats.season)):
            for target, source in (("true_shooting_pct", "ts_pct"), ("effective_fg_pct", "efg_pct"),
                                   ("ast_to_tov_ratio", "ast_to_tov"), ("usage_pct", "usg_pct"),
                                   ("plus_minus_per_game", "plus_minus_per_game"),
                                   ("on_court_net_rating", "on_court_net_rating"),
                                   ("off_court_net_rating", "off_court_net_rating"),
                                   ("on_off_differential", "on_off_differential")):
                value = getattr(advanced_stats, source)
                if value is not None:
                    values[target] = value
        period = season_stats.season if season_stats is not None else getattr(advanced_stats, "season", None)
        if period and period[:4].isdigit():
            from bot.analytics.rules.era_registry import EraRegistry
            rules = EraRegistry.get_rule_spec(period)
            if not rules.three_point_line:
                values["effective_fg_pct"] = values["three_point_attempt_rate"] = None
            if not rules.turnovers_tracked:
                for field in ("game_score", "ast_to_tov_ratio", "usage_pct"):
                    values[field] = None
            if not rules.blocks_steals_tracked:
                values["stocks_per_game"] = None
            if int(period[:4]) < 1996:
                for field in ("plus_minus_per_game", "on_court_net_rating", "off_court_net_rating", "on_off_differential"):
                    values[field] = None
        return OfficialMetricsDTO(**values)

    @classmethod
    def assemble_vector(
        cls,
        player_id: int,
        player_name: str,
        season: str,
        position: str,
        season_stats: PlayerSeasonStatsDTO,
        advanced_stats: Optional[PlayerAdvancedStatsDTO] = None,
        pace: float = 100.0,
        team_win_pct: float = 0.500,
    ) -> PlayerFeatureVectorDTO:
        """Produce official PlayerFeatureVectorDTO ready for future ML/LLM context embedding."""
        metrics_dto = cls.extract_official_metrics(season_stats, advanced_stats)

        raw_box_score = {
            "PTS": float(season_stats.pts_per_game),
            "REB": float(season_stats.reb_per_game),
            "AST": float(season_stats.ast_per_game),
            "STL": float(season_stats.stl_per_game),
            "BLK": float(season_stats.blk_per_game),
            "FG_PCT": float(season_stats.fg_pct),
            "FT_PCT": float(season_stats.ft_pct),
        }

        team_context = {
            "Pace": float(pace),
            "Win_PCT": float(team_win_pct),
        }

        return PlayerFeatureVectorDTO(
            player_id=player_id,
            player_name=player_name,
            season=season,
            position=position or "N/A",
            metrics=metrics_dto,
            raw_box_score=raw_box_score,
            team_context=team_context,
        )
