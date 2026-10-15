from copy import deepcopy

from pydantic import BaseModel, ConfigDict, PrivateAttr

from bot.schemas.stats import PlayerSeasonStatsDTO, TeamSeasonSplitDTO
from bot.services.screen_copy import copy_screen_value


def test_frozen_dto_nested_mutation_and_field_state_are_isolated():
    split = TeamSeasonSplitDTO(team_id=1, team_abbreviation="A", games_played=3, pts=4, ast=2)
    value = PlayerSeasonStatsDTO(season="2015-16", benchmarks={"PTS": {"league": 12.0}},
                                splits=[split], traded_teams=["A"])
    first, second = copy_screen_value(value), copy_screen_value(value)
    assert first == second == deepcopy(value)
    assert first.model_fields_set == value.model_fields_set
    assert first.model_fields_set is not value.model_fields_set
    first.benchmarks["PTS"]["league"] = 99
    first.traded_teams.append("B")
    first.splits.clear()
    first.model_fields_set.clear()
    assert second == value
    assert second.splits[0] is not split


def test_aliases_and_cycles_match_deepcopy_in_containers_and_dto():
    shared = {"items": []}
    source = [shared, shared]
    shared["items"].append(source)
    copied = copy_screen_value(source)
    assert copied is not source and copied[0] is copied[1]
    assert copied[0]["items"][0] is copied
    dto = PlayerSeasonStatsDTO(season="2015-16")
    object.__setattr__(dto, "recursive", dto)
    object.__setattr__(dto, "state", vars(dto))
    cloned = copy_screen_value(dto)
    assert cloned.recursive is cloned
    assert cloned.state is vars(cloned)


def test_private_extra_and_custom_copy_hooks_use_standard_semantics():
    class PrivateDTO(BaseModel):
        __module__ = "bot.schemas.stats"
        model_config = ConfigDict(frozen=True)
        items: list[int]
        _state: dict = PrivateAttr(default_factory=lambda: {"values": []})

    class ExtraDTO(BaseModel):
        __module__ = "bot.schemas.stats"
        model_config = ConfigDict(frozen=True, extra="allow")
        name: str

    class Custom:
        def __deepcopy__(self, memo):
            return {"custom": True}

    private = PrivateDTO(items=[1])
    cloned = copy_screen_value(private)
    cloned._state["values"].append(2)
    cloned.items.append(3)
    assert private._state == {"values": []} and private.items == [1]
    extra = ExtraDTO(name="a", details={"items": [1]})
    result = copy_screen_value(extra)
    result.details["items"].append(2)
    assert extra.details == {"items": [1]}
    assert copy_screen_value(Custom()) == {"custom": True}


def test_tuple_cycles_and_scalar_subclasses_keep_mutable_state():
    class MutableString(str):
        pass

    string = MutableString("name")
    string.items = [1]
    value = frozenset({string})
    clone = copy_screen_value(value)
    next(iter(clone)).items.append(2)
    assert string.items == [1]
    values = []
    pair = (values,)
    values.append(pair)
    result = copy_screen_value(pair)
    assert result[0][0] is result


def test_atomic_branches_keep_subclass_keys_and_shared_mutable_values():
    class Key(str):
        pass

    key = Key("name")
    key.items = [1]
    items = [None, 0, False, "text", b"bytes", 1.5]
    value = {key: items, "alias": items}
    result = copy_screen_value(value)
    cloned_key = next(item for item in result if type(item) is Key)
    cloned_key.items.append(2)
    result[cloned_key].append(3)
    assert key.items == [1]
    assert items == [None, 0, False, "text", b"bytes", 1.5]
    assert result[cloned_key] is result["alias"]
