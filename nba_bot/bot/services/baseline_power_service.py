"""Baseline player power rating and impact evaluation service."""
from typing import Optional

from bot.analytics.feature_extractor import FeatureExtractor
from bot.schemas.ml_features import MLInferenceResultDTO, PlayerFeatureVectorDTO
from bot.services.base_ai_analytics import BaseAIAnalyticsService
from bot.services.base_stats_provider import BaseStatsProvider
from bot.services.nba_api_adapter import NBAApiAdapter


class BaselinePowerService(BaseAIAnalyticsService):
    """Calculates player power ratings using normalized mathematical feature extraction."""

    def __init__(self, stats_provider: Optional[BaseStatsProvider] = None) -> None:
        """Initialize baseline AI analytics service with injected stats provider."""
        self.stats_provider = stats_provider or NBAApiAdapter()

    async def extract_features(
        self,
        player_id: int,
        season: Optional[str] = None,
    ) -> PlayerFeatureVectorDTO:
        """Extract and normalize raw stats into a PlayerFeatureVectorDTO."""
        bio = await self.stats_provider.get_player_bio(player_id)
        season_stats = await self.stats_provider.get_current_season_stats(player_id)

        try:
            advanced = await self.stats_provider.get_advanced_stats(player_id)
        except Exception:
            advanced = None

        player_name = getattr(bio, "full_name", getattr(bio, "name", "Player"))
        season_label = season or getattr(season_stats, "season", getattr(season_stats, "season_id", "2024-25"))
        vector_dto, _, _ = FeatureExtractor.assemble_vector(
            player_id=player_id,
            player_name=player_name,
            season=season_label,
            position=bio.position,
            season_stats=season_stats,
            advanced_stats=advanced,
            pace=100.0,
            team_win_pct=0.550,
        )
        return vector_dto

    async def calculate_power_rating(
        self,
        player_id: int,
        season: Optional[str] = None,
    ) -> MLInferenceResultDTO:
        """Compute composite power score, classify archetype, and produce structured conclusion."""
        bio = await self.stats_provider.get_player_bio(player_id)
        season_stats = await self.stats_provider.get_current_season_stats(player_id)

        try:
            advanced = await self.stats_provider.get_advanced_stats(player_id)
        except Exception:
            advanced = None

        player_name = getattr(bio, "full_name", getattr(bio, "name", "Player"))
        season_label = season or getattr(season_stats, "season", getattr(season_stats, "season_id", "2024-25"))

        vector_dto, off_score, def_score = FeatureExtractor.assemble_vector(
            player_id=player_id,
            player_name=player_name,
            season=season_label,
            position=bio.position,
            season_stats=season_stats,
            advanced_stats=advanced,
            pace=100.0,
            team_win_pct=0.550,
        )

        overall_power = self.calculate_overall_power(off_score, def_score)
        archetype = self.classify_archetype(off_score, def_score, bio.position, season_stats.ast_per_game)
        conclusion = self._generate_analytical_conclusion(
            player_name, overall_power, off_score, def_score, archetype, season_stats.pts_per_game, season=season_label
        )

        return MLInferenceResultDTO(
            overall_power_rating=overall_power,
            offense_rating=off_score,
            defense_rating=def_score,
            archetype=archetype,
            analytical_conclusion=conclusion,
        )

    @staticmethod
    def calculate_offense_score(pts: float, ts_pct: float, ast: float, tov: float) -> float:
        """Compute Offense Score = min(100.0, (PTS * 1.8) + (TS_PCT * 40.0) + (AST * 2.2) - (TOV * 2.0))."""
        return FeatureExtractor.calculate_offense_score(pts, ts_pct, ast, tov)

    @staticmethod
    def calculate_defense_score(dreb: float, blk: float, stl: float, team_win_pct: float) -> float:
        """Compute Defense Score = min(100.0, (DREB * 2.5) + (BLK * 8.0) + (STL * 9.0) + (Team_Win_PCT * 20.0))."""
        return FeatureExtractor.calculate_defense_score(dreb, blk, stl, team_win_pct)

    @staticmethod
    def calculate_overall_power(offense_score: float, defense_score: float) -> float:
        """Overall Power = 0.6 * Offense + 0.4 * Defense."""
        return round((0.6 * offense_score) + (0.4 * defense_score), 1)

    @staticmethod
    def classify_archetype(offense: float, defense: float, position: str = "", apg: float = 0.0) -> str:
        """Classify player into a distinct tactical archetype based on scores and role."""
        pos = (position or "").upper()
        if offense >= 75.0 and defense >= 65.0:
            if "G" in pos:
                return "Elite Two-Way Guard"
            if "C" in pos:
                return "Elite Two-Way Big"
            return "Elite Two-Way Wing"

        if offense >= 75.0:
            if apg >= 7.0:
                return "Offensive Engine & Playmaker"
            return "Offensive Engine"

        if offense >= 65.0 and defense >= 65.0:
            return "All-Around Impact Player"

        if defense >= 70.0:
            if "C" in pos or "F" in pos:
                return "Rim Protecting Big"
            return "Perimeter Lockdown Stopper"

        if apg >= 6.5:
            return "Floor General"

        return "Solid Contributor"

    @classmethod
    def generate_conclusion(
        cls,
        player_name: str,
        season: str,
        position: str,
        overall_power: float,
        offense_score: float,
        defense_score: float,
        archetype: str,
        ppg: float = 0.0,
    ) -> MLInferenceResultDTO:
        """Generate full MLInferenceResultDTO with structured text conclusion."""
        conclusion_text = cls._generate_analytical_conclusion(
            player_name, overall_power, offense_score, defense_score, archetype, ppg, season=season
        )
        return MLInferenceResultDTO(
            overall_power_rating=overall_power,
            offense_rating=offense_score,
            defense_rating=defense_score,
            archetype=archetype,
            analytical_conclusion=conclusion_text,
        )

    @staticmethod
    def _generate_analytical_conclusion(
        player_name: str,
        power: float,
        off_score: float,
        def_score: float,
        archetype: str,
        ppg: float = 0.0,
        season: str = "",
    ) -> str:
        """Generate structured analytical conclusion ready for LLM replacement in Sprint 6."""
        if power >= 85.0:
            tier = "суперзвезды первой величины (All-NBA 1st Team caliber)"
        elif power >= 75.0:
            tier = "звездного уровня (All-Star caliber)"
        elif power >= 65.0:
            tier = "ключевого стартового игрока франшизы (High-End Starter)"
        else:
            tier = "полезного ролевого исполнителя (Quality Rotation Player)"

        season_part = f" в сезоне {season}" if season else ""
        lines = [
            f"Игрок <b>{player_name}</b>{season_part} классифицирован аналитической моделью как <b>«{archetype}»</b> с общим Power Rating <b>{power}/100</b>.",
            f"Комплексная оценка атаки составляет <b>{off_score}/100</b> (результативность {ppg} очков), влияние на защиту оценено в <b>{def_score}/100</b>.",
            f"Текущий профиль соответствует уровню <i>{tier}</i> с высоким показателем чистого созидания на паркете.",
        ]
        return "\n\n".join(lines)

