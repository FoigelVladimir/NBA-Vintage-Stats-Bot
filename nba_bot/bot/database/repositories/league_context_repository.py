"""Repository for interacting with NBA historical league context, rules, and averages."""
from bot.utils.season import current_season
from typing import Any, ClassVar, Optional, Sequence
from sqlalchemy import desc, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.ext.asyncio import AsyncSession

from bot.analytics.rules.era_flags import EraRuleFlag
from bot.analytics.rules.era_registry import EraRegistry
from bot.database.models import SeasonLeagueContext
from bot.database.repositories.base import BaseRepository
from bot.schemas.league_context import EraCapabilitiesDTO, SeasonLeagueContextDTO


class LeagueContextRepository(BaseRepository[SeasonLeagueContext]):
    """Repository handling database operations and L1 read-through caching for league context."""

    _cache: ClassVar[dict[str, SeasonLeagueContextDTO]] = {}

    @classmethod
    def clear_cache(cls) -> None:
        """Clear the in-memory L1 cache."""
        cls._cache.clear()

    def __init__(self, session: AsyncSession) -> None:
        """Initialize LeagueContextRepository.

        Args:
            session: AsyncSession database session.
        """
        super().__init__(SeasonLeagueContext, session)

    def _to_dto(self, model: SeasonLeagueContext) -> SeasonLeagueContextDTO:
        """Convert SQLAlchemy model to immutable SeasonLeagueContextDTO.

        Args:
            model: SeasonLeagueContext instance.

        Returns:
            SeasonLeagueContextDTO representation.
        """
        capabilities = EraCapabilitiesDTO.from_flags(
            season=model.season,
            rule_flags=model.rule_flags,
            era_name=model.era_name,
            total_games_scheduled=model.games_per_team,
        )
        return SeasonLeagueContextDTO(
            season=model.season,
            pace=model.pace,
            ortg=model.ortg,
            drtg=model.drtg,
            lg_pts=model.lg_pts,
            lg_ts_pct=model.lg_ts_pct,
            lg_efg_pct=model.lg_efg_pct,
            lg_3par=model.lg_3par,
            lg_ftr=model.lg_ftr,
            era_capabilities=capabilities,
            advanced_payload=model.advanced_payload,
        )

    async def get_by_season(self, season: str) -> Optional[SeasonLeagueContextDTO]:
        """Fetch league context for a season with L1 in-memory read-through caching.

        Historical seasons (season != current_season()) are cached in memory (<0.01 ms).
        The active season is read dynamically from DB to avoid stale data.

        Args:
            season: Season identifier, e.g. '1998-99'.

        Returns:
            SeasonLeagueContextDTO if found, None otherwise.
        """
        if season != current_season() and season in self._cache:
            return self._cache[season]

        stmt = select(SeasonLeagueContext).where(SeasonLeagueContext.season == season)
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()

        if model is None:
            return None

        dto = self._to_dto(model)
        if season != current_season():
            self._cache[season] = dto
        return dto

    async def get_by_season_id(self, season_id: str) -> Optional[SeasonLeagueContextDTO]:
        """Alias for get_by_season for backward compatibility.

        Args:
            season_id: Season identifier.

        Returns:
            SeasonLeagueContextDTO if found, None otherwise.
        """
        return await self.get_by_season(season_id)

    async def get_or_create_default(self, season: str) -> SeasonLeagueContextDTO:
        """Fetch existing context or create and persist default baseline context from EraRegistry.

        Args:
            season: Season identifier.

        Returns:
            SeasonLeagueContextDTO instance.
        """
        existing = await self.get_by_season(season)
        if existing is not None:
            return existing

        spec = EraRegistry.get_rule_spec(season)
        cap_dto = EraCapabilitiesDTO.from_spec(spec)

        baseline = await self.get_by_season("2025-26")
        fallback_payload: Optional[dict[str, Any]] = None
        if baseline and baseline.advanced_payload:
            fallback_payload = dict(baseline.advanced_payload)
        else:
            from bot.database.seed_league_context import calculate_season_benchmarks, RAW_HISTORICAL_LEAGUE_STATS
            fallback_payload = {"benchmarks": calculate_season_benchmarks("2025-26", RAW_HISTORICAL_LEAGUE_STATS[0])}

        default_dto = SeasonLeagueContextDTO(
            season=season,
            pace=None,
            ortg=None,
            drtg=None,
            lg_pts=100.0,
            lg_ts_pct=None,
            lg_efg_pct=None,
            lg_3par=None,
            lg_ftr=None,
            era_capabilities=cap_dto,
            advanced_payload=fallback_payload,
        )
        await self.save_context(default_dto)
        return default_dto

    async def get_all_contexts(self) -> list[SeasonLeagueContextDTO]:
        """Fetch all historical season league contexts ordered descending by season.

        Returns:
            List of SeasonLeagueContextDTO instances.
        """
        stmt = select(SeasonLeagueContext).order_by(desc(SeasonLeagueContext.season))
        result = await self.session.execute(stmt)
        models = result.scalars().all()

        dtos: list[SeasonLeagueContextDTO] = []
        for model in models:
            dto = self._to_dto(model)
            if model.season != current_season():
                self._cache[model.season] = dto
            dtos.append(dto)
        return dtos

    async def prewarm_cache(self) -> int:
        """Pre-populate L1 cache with all historical seasons from database.

        Returns:
            Number of historical seasons loaded into cache.
        """
        stmt = select(SeasonLeagueContext).where(SeasonLeagueContext.season != current_season())
        result = await self.session.execute(stmt)
        models = result.scalars().all()

        count = 0
        for model in models:
            self._cache[model.season] = self._to_dto(model)
            count += 1
        return count

    async def save_context(self, dto: SeasonLeagueContextDTO) -> None:
        """Persist or update a single SeasonLeagueContextDTO and update cache.

        Args:
            dto: SeasonLeagueContextDTO to persist.
        """
        record: dict[str, Any] = {
            "season": dto.season,
            "pace": dto.pace,
            "ortg": dto.ortg,
            "drtg": dto.drtg,
            "lg_pts": dto.lg_pts,
            "lg_ts_pct": dto.lg_ts_pct,
            "lg_efg_pct": dto.lg_efg_pct,
            "lg_3par": dto.lg_3par,
            "lg_ftr": dto.lg_ftr,
            "rule_flags": dto.era_capabilities.rule_flags,
            "era_name": dto.era_capabilities.era_name,
            "games_per_team": dto.era_capabilities.total_games_scheduled,
            "advanced_payload": dto.advanced_payload,
        }

        stmt = insert(SeasonLeagueContext).values([record])
        stmt = stmt.on_conflict_do_update(
            index_elements=[SeasonLeagueContext.season],
            set_={
                col.name: getattr(stmt.excluded, col.name)
                for col in SeasonLeagueContext.__table__.columns
                if col.name != "season"
            },
        )
        await self._execute_write([stmt])

        if dto.season != current_season():
            self._cache[dto.season] = dto

    async def bulk_upsert(
        self,
        contexts_data: Sequence[SeasonLeagueContextDTO | dict[str, Any]],
    ) -> int:
        """Insert or update multiple season league context records.

        Args:
            contexts_data: Sequence of SeasonLeagueContextDTO instances or dicts.

        Returns:
            Count of upserted records.
        """
        if not contexts_data:
            return 0

        raw_records: list[dict[str, Any]] = []
        for item in contexts_data:
            if isinstance(item, SeasonLeagueContextDTO):
                raw_records.append({
                    "season": item.season,
                    "pace": item.pace,
                    "ortg": item.ortg,
                    "drtg": item.drtg,
                    "lg_pts": item.lg_pts,
                    "lg_ts_pct": item.lg_ts_pct,
                    "lg_efg_pct": item.lg_efg_pct,
                    "lg_3par": item.lg_3par,
                    "lg_ftr": item.lg_ftr,
                    "rule_flags": item.era_capabilities.rule_flags,
                    "era_name": item.era_capabilities.era_name,
                    "games_per_team": item.era_capabilities.total_games_scheduled,
                    "advanced_payload": item.advanced_payload,
                })
            else:
                raw_records.append(dict(item))

        stmt = insert(SeasonLeagueContext).values(raw_records)
        stmt = stmt.on_conflict_do_update(
            index_elements=[SeasonLeagueContext.season],
            set_={
                col.name: getattr(stmt.excluded, col.name)
                for col in SeasonLeagueContext.__table__.columns
                if col.name != "season"
            },
        )
        await self._execute_write([stmt])

        for item in contexts_data:
            if isinstance(item, SeasonLeagueContextDTO) and item.season != current_season():
                self._cache[item.season] = item

        return len(raw_records)
