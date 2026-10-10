"""Bounded, per-user refresh cooldown using monotonic time."""
import time


class RefreshCooldown:
    def __init__(self, seconds=10, capacity=5000):
        self.seconds, self.capacity = seconds, capacity
        self.last = {}

    def allow(self, user_id, resource):
        now = time.monotonic()
        key = (user_id, resource)
        previous = self.last.get(key)
        if previous is not None and now - previous < self.seconds:
            return False
        self.last = {k: t for k, t in self.last.items() if now - t < self.seconds}
        if len(self.last) >= self.capacity:
            self.last.pop(next(iter(self.last)))
        self.last[key] = now
        return True
