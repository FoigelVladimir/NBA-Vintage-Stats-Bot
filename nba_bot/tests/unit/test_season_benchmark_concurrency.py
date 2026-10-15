"""Cold calculations are shared; unrelated seasons can still run concurrently."""

from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from threading import Barrier, Lock
from time import sleep

from bot.database import season_benchmarks


def test_same_cold_season_is_computed_once(monkeypatch):
    started = Barrier(8)
    guard = Lock()
    calls = []

    @lru_cache(maxsize=160)
    def calculate(path, mtime, year):
        with guard:
            calls.append((path, mtime, year))
        sleep(.05)
        return {}, {"league": {"GP": 82}}

    monkeypatch.setattr(season_benchmarks, "_season_cached", calculate)

    def read(_):
        started.wait(timeout=5)
        return season_benchmarks._season("test", 1, 2025)

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(read, range(8)))
    assert len(calls) == 1
    assert all(result == ({}, {"league": {"GP": 82}}) for result in results)
    assert not season_benchmarks._season_locks


def test_different_seasons_are_not_serialized(monkeypatch):
    simultaneous = Barrier(2)

    def calculate(path, mtime, year):
        simultaneous.wait(timeout=5)
        return {}, {"league": {"year": year}}

    monkeypatch.setattr(season_benchmarks, "_season_cached", calculate)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda year: season_benchmarks._season("test", 1, year), [2024, 2025]))
    assert [result[1]["league"]["year"] for result in results] == [2024, 2025]
