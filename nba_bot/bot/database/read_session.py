"""Buffered, detached reads that release a pool connection after each query.

Screen composition does not require a transaction spanning several independent
repositories. Mutations still belong to the dedicated database writer.
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import TextClause


class ShortReadSession(AsyncSession):
    """Read facade compatible with repository query methods, without a held lease.

Results are buffered by SQLAlchemy before the inner session closes. ORM rows
are detached, with their loaded columns intact; lazy loading is unsupported.
Use a regular AsyncSession for explicit transactions and streaming reads.
"""

    def _empty_facade(self):
        return (type(self) is ShortReadSession and type(self.sync_session) is Session
                and not self.sync_session.in_transaction())

    async def close(self):
        if self._empty_facade():
            # This facade never borrowed a connection. Session.close has no IO
            # here; retain ordinary async cleanup for explicit connection users.
            self.sync_session.close()
        else:
            await super().close()

    async def rollback(self):
        if not self._empty_facade():
            await super().rollback()

    async def __aexit__(self, exc_type, exc_value, traceback):
        if self._empty_facade():
            await self.close()
        else:
            await super().__aexit__(exc_type, exc_value, traceback)

    async def _read(self, method, *args, **kwargs):
        if type(self) is ShortReadSession and self.info.get('native_reads', True):
            from bot.database.native_reads import native_reader

            reader = native_reader(self.bind, method, args, kwargs)
            if reader is not None:
                return await reader.read(method, *args, **kwargs)
        async with AsyncSession(
            bind=self.bind, autoflush=False, expire_on_commit=False
        ) as reader:
            return await getattr(reader, method)(*args, **kwargs)

    @staticmethod
    def _check_select(statement):
        textual_select = isinstance(statement, TextClause) and (
            statement.text.lstrip().split(None, 1)[0].upper() == "SELECT"
            if statement.text.strip() else False
        )
        if not getattr(statement, "is_select", False) and not textual_select:
            raise ValueError("Read sessions accept SELECT only; use the database writer")

    async def execute(self, statement, *args, **kwargs):
        self._check_select(statement)
        return await self._read("execute", statement, *args, **kwargs)

    async def scalar(self, statement, *args, **kwargs):
        self._check_select(statement)
        return await self._read("scalar", statement, *args, **kwargs)

    async def scalars(self, statement, *args, **kwargs):
        self._check_select(statement)
        return await self._read("scalars", statement, *args, **kwargs)

    async def get(self, entity, ident, **kwargs):
        if kwargs.get("with_for_update"):
            raise ValueError("Locking reads require an explicit writer transaction")
        return await self._read("get", entity, ident, **kwargs)

    def add(self, instance, *, _warn=True):
        raise ValueError("ORM mutations must use the database writer")

    def add_all(self, instances):
        raise ValueError("ORM mutations must use the database writer")

    async def delete(self, instance):
        raise ValueError("ORM mutations must use the database writer")

    def begin(self):
        raise ValueError("Explicit transactions must use a regular AsyncSession")

    def begin_nested(self):
        raise ValueError("Explicit transactions must use a regular AsyncSession")

    async def stream(self, *args, **kwargs):
        raise ValueError("Streaming reads must use a regular AsyncSession")

    async def stream_scalars(self, *args, **kwargs):
        raise ValueError("Streaming reads must use a regular AsyncSession")
