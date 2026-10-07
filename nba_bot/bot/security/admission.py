"""Bounded, process-local monotonic windows; no database schema changes."""
from collections import deque
from contextvars import ContextVar
from dataclasses import dataclass
import time


class AdmissionDenied(ValueError):
    """No new refresh work admitted; saved data remains readable."""


class WindowBudget:
    def __init__(self, limit=10, seconds=60.0, *, clock=time.monotonic, max_keys=10000):
        if limit < 1 or seconds <= 0 or max_keys < 1:
            raise ValueError('positive budget settings required')
        self.limit, self.seconds = limit, seconds
        self.clock, self.max_keys = clock, max_keys
        self.entries = {}
        self.last_cleanup = clock()

    def take(self, key):
        now = self.clock()
        if now - self.last_cleanup >= self.seconds or len(self.entries) >= self.max_keys:
            self.entries = {k: v for k, v in self.entries.items() if v and v[-1] > now - self.seconds}
            self.last_cleanup = now
        timestamps = self.entries.get(key)
        if timestamps is None:
            if len(self.entries) >= self.max_keys:
                return False
            timestamps = self.entries[key] = deque()
        while timestamps and timestamps[0] <= now - self.seconds:
            timestamps.popleft()
        if len(timestamps) >= self.limit:
            return False
        timestamps.append(now)
        return True


@dataclass(frozen=True)
class RequestAdmission:
    principal: tuple[str, int]
    budget: WindowBudget

    def take_job(self):
        if not self.budget.take(self.principal):
            raise AdmissionDenied('Лимит обновлений исчерпан. Повторите позже.')


request_admission: ContextVar[RequestAdmission | None] = ContextVar('request_admission', default=None)
