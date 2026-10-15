"""Reusing a validation schema must never reuse or weaken validated data."""
from concurrent.futures import ThreadPoolExecutor

import pytest
from pydantic import ValidationError

from bot.schemas.operations import RESULT_TYPES, result_adapter


def test_cached_schema_validates_each_current_payload():
    adapter = result_adapter("get_active_player_stats")
    first = adapter.validate_python({"2544": {"season": "2025-26", "gp": 2, "pts_per_game": 10}})
    second = adapter.validate_python({"2544": {"season": "2025-26", "gp": 3, "pts_per_game": 20}})
    assert first[2544].gp == 2 and second[2544].gp == 3
    first[2544] = first[2544].model_copy(update={"pts_per_game": 999})
    assert second[2544].pts_per_game == 20
    with pytest.raises(ValidationError):
        adapter.validate_python({"2544": {"season": "2025-26", "gp": "invalid"}})
    assert adapter.validate_python({}) == {}


def test_changed_registry_type_does_not_use_old_schema(monkeypatch):
    assert result_adapter("get_current_season_stats").validate_python(None) is None
    monkeypatch.setitem(RESULT_TYPES, "get_current_season_stats", list[int])
    assert result_adapter("get_current_season_stats").validate_python(["12"]) == [12]
    with pytest.raises(ValidationError):
        result_adapter("get_current_season_stats").validate_python(None)


def test_threads_validate_independent_payloads_with_one_schema():
    adapter = result_adapter("get_active_player_stats")
    def validate(number):
        return adapter.validate_python({str(number): {"season": "2025-26", "gp": number}})
    with ThreadPoolExecutor(max_workers=8) as executor:
        values = list(executor.map(validate, range(1, 33)))
    assert [value[number].gp for number, value in enumerate(values, start=1)] == list(range(1, 33))
    values[0].clear()
    assert values[1][2].gp == 2
