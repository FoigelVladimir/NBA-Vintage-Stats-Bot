import pytest
from pydantic import ConfigDict, PrivateAttr, ValidationError
from aiogram.filters.callback_data import CallbackData

from bot.keyboards.callback_cache import CachedCallbackData, _packed, _parsed, pack_callback
from bot.keyboards.player import PlayerNavCallback, get_player_card_kb
from bot.keyboards.team import TeamNavCallback
from bot.keyboards.scoreboard import BoxScoreNavCallback


def test_packed_values_keep_class_arguments_alias_and_validation():
    _packed.cache_clear()
    arguments = {"player_id": 2544, "action": "season_detail", "season": "2015-16"}
    expected = PlayerNavCallback(**arguments).pack()
    assert pack_callback(PlayerNavCallback, **arguments) == expected
    assert pack_callback(PlayerNavCallback, **arguments) == expected
    assert _packed.cache_info().hits == 1
    assert arguments["season"] == "2015-16"
    assert PlayerNavCallback.unpack(expected).sub_key == "2015-16"
    assert pack_callback(PlayerNavCallback, player_id=201939, action="card") != pack_callback(
        PlayerNavCallback, player_id=2544, action="card")
    assert pack_callback(TeamNavCallback, action="card", team_id=2544).startswith("team:")
    for invalid in ("invalid:separator", "я"*40):
        with pytest.raises(ValueError):
            pack_callback(PlayerNavCallback, player_id=2544, action=invalid)
    with pytest.raises(ValidationError):
        pack_callback(PlayerNavCallback, player_id=[2544], action="card")


def test_keyboard_mutations_and_status_arguments_are_not_cached():
    first = get_player_card_kb(2544, True)
    expected = first.model_dump()
    first.inline_keyboard[0][0].text = "mutated"
    first.inline_keyboard.pop()
    second = get_player_card_kb(2544, True)
    assert second.model_dump() == expected
    inactive = get_player_card_kb(2544, False)
    assert not any("gamelog" in (button.callback_data or "")
                   for row in inactive.inline_keyboard for button in row)


def test_pack_cache_preserves_strict_raw_type_validation():
    class StrictCallback(CallbackData, prefix="strict"):
        model_config = ConfigDict(strict=True)
        page: int

    assert pack_callback(StrictCallback, page=1) == "strict:1"
    with pytest.raises(ValidationError):
        pack_callback(StrictCallback, page=True)


def test_parse_cache_returns_independent_models_and_field_state():
    _parsed.cache_clear()
    raw = PlayerNavCallback(player_id=2544, action="card").pack()
    first = PlayerNavCallback.unpack(raw)
    expected = first.model_dump()
    first.player_id = 201939
    first.model_fields_set.clear()
    second = PlayerNavCallback.unpack(raw)
    assert second.model_dump() == expected
    assert second.model_fields_set
    assert _parsed.cache_info().hits == 1
    stored = _parsed.cache_info().currsize
    for _ in range(2):
        for raw, error in (("wrong:prefix", TypeError), ("wrong:2544:card::1:", ValueError)):
            with pytest.raises(error):
                PlayerNavCallback.unpack(raw)
    assert _parsed.cache_info().currsize == stored


def test_legacy_team_and_boxscore_formats_still_resolve():
    team = TeamNavCallback.unpack("team:roster:1610612747:East:1")
    assert team.team_id == 1610612747 and team.origin_page == 0 and team.season is None
    box = BoxScoreNavCallback.unpack("boxscore:0012600042:home:1")
    assert box.game_id == "0012600042" and box.snapshot_id == 0 and box.date_str == ""
    assert TeamNavCallback.unpack(team.pack()) == team
    assert BoxScoreNavCallback.unpack(box.pack()) == box


def test_callback_private_state_is_not_cached():
    class PrivateCallback(CachedCallbackData, prefix="private"):
        __module__ = "bot.keyboards.test"
        page: int
        _state: dict = PrivateAttr(default_factory=lambda: {"items": []})

    _parsed.cache_clear()
    first = PrivateCallback.unpack("private:1")
    first._state["items"].append(1)
    second = PrivateCallback.unpack("private:1")
    assert second._state == {"items": []}
    assert _parsed.cache_info().currsize == 0
