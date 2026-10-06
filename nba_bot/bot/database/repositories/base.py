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
