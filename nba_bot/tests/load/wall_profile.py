"""Bounded wall diagnostics without a function profiler; never SLA evidence."""
import asyncio
from contextvars import ContextVar
from functools import wraps
import hashlib
import json
from pathlib import Path
import time
import threading

from tests.load.cpu_profile import Durations


class WallProfile:
    def __init__(self):
        self.started = self.active = False
        self.listeners = []
        self.loop_task = None
        self.original_read = self.original_copy = None
        self.original_thread = self.original_pending = None
        self.current = ContextVar("load_wall_read", default=None)
        self.reads = Durations()
        self.before_sql = Durations()
        self.after_sql = Durations()
        self.sql = Durations()
        self.copy = Durations()
        self.loop_lag = Durations()
        self.sql_errors = 0
        self.shapes = {}
        self.methods = {}
        self.thread_work = {}
        self.pending_work = {}
        self.gate = threading.Lock()

    def start(self):
        if self.started:
            return
        from sqlalchemy import event
        from sqlalchemy.engine import Engine
        from bot.database.read_session import ShortReadSession
        from bot.services import shared_reads
        from bot.domain.pending_reads import PendingReads
        self.original_read = original = ShortReadSession._read
        self.original_copy = original_copy = shared_reads.copy_screen_value
        self.original_thread = original_thread = asyncio.to_thread
        self.original_pending = original_pending = PendingReads.run

        @wraps(original_thread)
        async def measured_thread(function, *args, **kwargs):
            submitted = time.perf_counter()
            name = getattr(function, "__qualname__", type(function).__name__)
            times = {}

            def work():
                before = time.perf_counter()
                try:
                    return function(*args, **kwargs)
                finally:
                    end = time.perf_counter()
                    times["end"] = end
                    if self.active:
                        with self.gate:
                            if name in self.thread_work or len(self.thread_work) < 128:
                                metrics = self.thread_work.setdefault(name, {
                                    key: Durations() for key in ("queue", "execution", "delivery")})
                                metrics["queue"].add(before-submitted)
                                metrics["execution"].add(end-before)

            try:
                return await original_thread(work)
            finally:
                if self.active and "end" in times:
                    with self.gate:
                        if name in self.thread_work:
                            self.thread_work[name]["delivery"].add(time.perf_counter()-times["end"])

        @wraps(original_pending)
        async def measured_pending(group, key, operation):
            # The remaining tuple item is an encoded argument string; never
            # retain or display it. Persist only the static method name.
            name = key[1] if isinstance(key, tuple) and len(key) == 3 else (
                key[0] if isinstance(key, tuple) and key and isinstance(key[0], str) else "other")
            before = time.perf_counter()
            try:
                return await original_pending(group, key, operation)
            finally:
                if self.active and (name in self.pending_work or len(self.pending_work) < 128):
                    self.pending_work.setdefault(name, Durations()).add(time.perf_counter()-before)

        @wraps(original)
        async def measured_read(reader, method, *args, **kwargs):
            before = time.perf_counter()
            state = {"started": before, "first_sql": None, "last_sql": None}
            token = self.current.set(state)
            try:
                return await original(reader, method, *args, **kwargs)
            finally:
                self.current.reset(token)
                if self.active:
                    finished = time.perf_counter()
                    self.reads.add(finished-before)
                    self.methods.setdefault(method, Durations()).add(finished-before)
                    if state["first_sql"] is not None:
                        self.before_sql.add(state["first_sql"]-before)
                    if state["last_sql"] is not None:
                        self.after_sql.add(finished-state["last_sql"])

        def measured_copy(value, *args, **kwargs):
            before = time.perf_counter()
            try:
                return original_copy(value, *args, **kwargs)
            finally:
                if self.active:
                    self.copy.add(time.perf_counter()-before)

        def before_sql(connection, cursor, statement, parameters, context, many):
            if self.active:
                before = time.perf_counter()
                context._load_wall_started = before
                state = self.current.get()
                if state is not None and state["first_sql"] is None:
                    state["first_sql"] = before

        def finished(context, statement, failed=False):
            before = getattr(context, "_load_wall_started", None)
            if not self.active or before is None:
                return
            context._load_wall_started = None
            end = time.perf_counter()
            self.sql.add(end-before)
            self.sql_errors += int(failed)
            state = self.current.get()
            if state is not None:
                state["last_sql"] = end
            key = hashlib.sha256(statement.encode()).hexdigest()[:16]
            if key in self.shapes or len(self.shapes) < 128:
                self.shapes.setdefault(key, Durations()).add(end-before)

        def after_sql(connection, cursor, statement, parameters, context, many):
            finished(context, statement)

        def sql_error(context):
            if context.execution_context is not None:
                finished(context.execution_context, context.statement or "", True)

        for name, callback in (("before_cursor_execute", before_sql),
                               ("after_cursor_execute", after_sql), ("handle_error", sql_error)):
            event.listen(Engine, name, callback)
            self.listeners.append((Engine, name, callback))
        ShortReadSession._read = measured_read
        shared_reads.copy_screen_value = measured_copy
        asyncio.to_thread = measured_thread
        PendingReads.run = measured_pending
        self.started = self.active = True
        self.loop_task = asyncio.create_task(self._sample_loop())

    async def _sample_loop(self):
        while self.active:
            due = time.perf_counter()+.1
            await asyncio.sleep(.1)
            if self.active:
                self.loop_lag.add(max(0.0, time.perf_counter()-due))

    async def stop(self):
        from sqlalchemy import event
        from bot.database.read_session import ShortReadSession
        from bot.services import shared_reads
        from bot.domain.pending_reads import PendingReads
        self.active = False
        if self.loop_task is not None:
            self.loop_task.cancel()
            await asyncio.gather(self.loop_task, return_exceptions=True)
        if self.original_read is not None:
            ShortReadSession._read = self.original_read
            shared_reads.copy_screen_value = self.original_copy
            asyncio.to_thread = self.original_thread
            PendingReads.run = self.original_pending
        for target, name, callback in self.listeners:
            event.remove(target, name, callback)
        self.listeners.clear()

    def dump(self, directory: Path):
        evidence = {
            "clock": "wall", "started": self.started, "stopped": not self.active,
            "diagnostic_only": True,
            "scope": "before_sql includes setup/compile/pool wait; sql includes driver wait; "
                     "after_sql includes ORM/buffering/cleanup; native archive SQL excluded; "
                     "root_screen_copy covers service SharedReads only; "
                     "thread_work queue/execution/delivery includes native archive helpers; "
                     "overlapping totals are not elapsed runtime; tail quantiles last4096",
            "buffered_reads": self.reads.summary(), "before_sql": self.before_sql.summary(),
            "sql": self.sql.summary(), "after_sql": self.after_sql.summary(),
            "root_screen_copy": self.copy.summary(), "loop_lag": self.loop_lag.summary(),
            "sql_errors": self.sql_errors,
            "read_methods": {key: value.summary() for key, value in self.methods.items()},
            "sql_shapes": {key: value.summary() for key, value in self.shapes.items()},
            "pending_methods": {key: value.summary() for key, value in self.pending_work.items()},
            "thread_work": {key: {stage: metric.summary() for stage, metric in metrics.items()}
                            for key, metrics in self.thread_work.items()},
        }
        (directory / "wall-profile.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
