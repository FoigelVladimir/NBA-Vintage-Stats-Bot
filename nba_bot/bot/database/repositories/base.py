"""Base repository providing generic CRUD operations with SQLAlchemy 2.0."""
from typing import Any, Generic, Optional, Sequence, Type, TypeVar
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.base import Base
from bot.database.write_operations import write_statements
from sqlalchemy.sql import Executable

ModelType = TypeVar("ModelType", bound=Base)


class BaseRepository(Generic[ModelType]):
    """Generic async repository interface."""

    def __init__(self, model: Type[ModelType], session: AsyncSession) -> None:
        """Initialize repository with model class and active database session.

        Args:
            model: SQLAlchemy declarative model class.
            session: AsyncSession instance.
        """
        self.model = model
        self.session = session

    async def _execute_write(self, statements: Sequence[Executable]) -> None:
        """Persist repository mutations through the shared production writer."""
        await write_statements(self.session, statements)

    async def get_by_id(self, entity_id: Any) -> Optional[ModelType]:
        """Fetch a single entity by its primary key.

        Args:
            entity_id: Primary key value.

        Returns:
            Model instance if found, None otherwise.
        """
        stmt = select(self.model).where(self.model.id == entity_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_all(self, limit: Optional[int] = None, offset: Optional[int] = None) -> Sequence[ModelType]:
        """Fetch all entities with optional pagination.

        Args:
            limit: Maximum number of rows to retrieve.
            offset: Number of rows to skip.

        Returns:
            Sequence of model instances.
        """
        stmt = select(self.model)
        if offset is not None:
            stmt = stmt.offset(offset)
        if limit is not None:
            stmt = stmt.limit(limit)
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def count(self) -> int:
        """Count total rows in the model's table.

        Returns:
            Total integer count.
        """
        stmt = select(func.count()).select_from(self.model)
        result = await self.session.execute(stmt)
        return result.scalar_one() or 0


    async def _ordered_unique(self, statement, *fields):
        rows = (await self.session.execute(statement)).scalars().all()
        seen, result = set(), []
        for row in rows:
            key = tuple(getattr(row, field) for field in fields)
            if key not in seen:
                seen.add(key)
                result.append(row)
        return result

    async def _replace_seasons(self, records: list[dict[str, Any]]) -> int:
        """Replace supplied seasons in one writer operation, preserving 500-row chunks."""
        from sqlalchemy import delete
        from sqlalchemy.dialects.sqlite import insert
        if not records:
            return 0
        seasons = {r["season"] for r in records if "season" in r}
        statements = [delete(self.model).where(self.model.season.in_(seasons))] if seasons else []
        statements.extend(insert(self.model).values(records[i:i + 500]) for i in range(0, len(records), 500))
        await self._execute_write(statements)
        return len(records)
