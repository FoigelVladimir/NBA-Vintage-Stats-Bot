"""Optional, bounded diagnostics confined to the disposable load application."""
import asyncio
from collections import deque
from functools import wraps
import hashlib
import json
import math
from pathlib import Path
import threading
import time


class Durations:
    """Totals over the whole interval; quantiles over the last 4096 observations."""

    def __init__(self):
        self.count = 0
        self.total = 0.0
        self.maximum = 0.0
        self.tail = deque(maxlen=4096)

    def add(self, duration):
        self.count += 1
        self.total += duration
        self.maximum = max(self.maximum, duration)
        self.tail.append(duration)

    def summary(self):
        ordered = sorted(self.tail)
        return {"count": self.count, "total_seconds": self.total,
                "max_seconds": self.maximum, "tail_count": len(ordered),
                "tail_p95_seconds": ordered[math.ceil(len(ordered)*.95)-1] if ordered else None,
                "tail_p99_seconds": ordered[math.ceil(len(ordered)*.99)-1] if ordered else None}


class CPUProfile:
    def __init__(self):
        import yappi
        self.yappi = yappi
        self.main_tag = threading.get_ident()
        self.started = False
        self.active = False
        self.loop_task = None
        self.original_read = None
        self.read_class = None
        self.listeners = []
        self.reads = Durations()
        self.sql = Durations()
        self.sql_errors = 0
        self.loop_lag = Durations()
        self.shapes = {}
        self.gate = threading.Lock()

    def start(self):
        if self.started:
            return
        from sqlalchemy import event
        from sqlalchemy.engine import Engine
        from bot.database.read_session import ShortReadSession
        self.yappi.clear_stats()
        self.yappi.set_clock_type("cpu")
        self.yappi.set_context_backend("greenlet")
        self.yappi.set_tag_callback(threading.get_ident)
        self.original_read = ShortReadSession._read
        self.read_class = ShortReadSession
        original = self.original_read

        @wraps(original)
        async def measured_read(reader, *args, **kwargs):
            before = time.perf_counter()
            try:
                return await original(reader, *args, **kwargs)
            finally:
                if self.active:
                    self.reads.add(time.perf_counter()-before)

        ShortReadSession._read = measured_read

        def before_sql(connection, cursor, statement, parameters, context, many):
            if self.active:
                context._load_cpu_started = time.perf_counter()

        def finished(context, statement, failed=False):
            before = getattr(context, "_load_cpu_started", None)
            if not self.active or before is None:
                return
            duration = time.perf_counter()-before
            # Never persist bound values or literal SQL. Group by a digest only.
            key = hashlib.sha256(statement.encode()).hexdigest()[:16]
            with self.gate:
                self.sql.add(duration)
                self.sql_errors += int(failed)
                if key in self.shapes or len(self.shapes) < 128:
                    self.shapes.setdefault(key, Durations()).add(duration)

        def after_sql(connection, cursor, statement, parameters, context, many):
            finished(context, statement)

        def sql_error(context):
            if context.execution_context is not None:
                finished(context.execution_context, context.statement or "", True)

        for name, callback in (("before_cursor_execute", before_sql),
                               ("after_cursor_execute", after_sql), ("handle_error", sql_error)):
            event.listen(Engine, name, callback)
            self.listeners.append((Engine, name, callback))
        self.started = self.active = True
        self.loop_task = asyncio.create_task(self._sample_loop())
        self.yappi.start(builtins=True, profile_threads=True, profile_greenlets=True)

    async def _sample_loop(self):
        while self.active:
            due = time.perf_counter()+.1
            await asyncio.sleep(.1)
            if self.active:
                self.loop_lag.add(max(0.0, time.perf_counter()-due))

    async def stop(self):
        from sqlalchemy import event
        self.active = False
        if self.started:
            self.yappi.stop()
        if self.loop_task is not None:
            self.loop_task.cancel()
            await asyncio.gather(self.loop_task, return_exceptions=True)
        if self.read_class is not None:
            self.read_class._read = self.original_read
        for target, name, callback in self.listeners:
            event.remove(target, name, callback)
        self.listeners.clear()

    def dump(self, directory: Path):
        def functions(stats):
            return [{"name": s.name, "module": s.module, "lineno": s.lineno,
                     "calls": s.ncall, "cpu_total_seconds": s.ttot,
                     "cpu_self_seconds": s.tsub, "thread_tag": s.tag, "context_id": s.ctx_id}
                    for s in sorted(stats, key=lambda s: s.tsub, reverse=True)[:300]]
        all_stats = self.yappi.get_func_stats()
        main_stats = self.yappi.get_func_stats(tag=self.main_tag)
        all_stats.save(str(directory / "cpu-runtime.pstats"), type="pstat")
        main_stats.save(str(directory / "cpu-main.pstats"), type="pstat")
        contexts = sorted(self.yappi.get_greenlet_stats(), key=lambda s: s.ttot, reverse=True)
        evidence = {"clock": "cpu", "backend": "greenlet", "main_thread_tag": self.main_tag,
                    "started": self.started, "stopped": not self.active,
                    "sql_scope": "SQLAlchemy cursor events; excludes raw native archive SQLite; includes driver waits",
                    "read_scope": "ShortReadSession buffered call including pool, SQL, ORM and cleanup; overlapping totals",
                    "quantile_scope": "last 4096 observations per metric; totals cover diagnostic interval",
                    "buffered_reads": self.reads.summary(), "sql": self.sql.summary(),
                    "sql_errors": self.sql_errors, "loop_lag": self.loop_lag.summary(),
                    "sql_shapes": {k: v.summary() for k, v in self.shapes.items()},
                    "runtime_functions": functions(all_stats), "main_functions": functions(main_stats),
                    "greenlet_context_count": len(contexts),
                    "greenlet_contexts": [{"id": s.id, "name": s.name, "cpu_seconds": s.ttot,
                                           "switches": s.sched_count} for s in contexts[:100]]}
        (directory / "cpu-profile.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
        self.yappi.clear_stats()
