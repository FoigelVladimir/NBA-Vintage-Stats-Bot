import pytest
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from pydantic import ValidationError

from bot.keyboards.markup_cache import make_button, cache_markup, _button_template
from bot.players.keyboards import get_player_card_kb, get_back_to_card_kb
from bot.teams.keyboards import get_team_section_back_kb


def test_button_models_fields_and_bot_context_are_independent():
    _button_template.cache_clear()
    values = dict(text="Карьера", callback_data="pnav:2544:career::1:")
    original = InlineKeyboardButton(**values)
    first, second = make_button(**values), make_button(**values)
    assert first.model_dump() == second.model_dump() == original.model_dump()
    assert first.model_fields_set == original.model_fields_set
    first.text = "Changed"
    first.model_fields_set.clear()
    first.as_(Bot("123456789:AA_PLACEHOLDER_TOKEN_SET_YOUR_KEY_IN_ENV"))
    assert second.bot is None and make_button(**values).bot is None
    assert second.text == make_button(**values).text == original.text
    assert second.model_fields_set == original.model_fields_set
    assert _button_template.cache_info().hits >= 2


def test_button_extra_and_nested_state_are_not_retained():
    first = make_button(text="A", web_app=WebAppInfo(url="https://example.invalid"))
    second = make_button(text="A", web_app=WebAppInfo(url="https://example.invalid"))
    first.web_app.model_fields_set.clear()
    assert second.web_app.url == "https://example.invalid"
    assert second.web_app.model_fields_set == {"url"}
    first = make_button(text="A", custom="extra")
    first.model_extra["custom"] = "Changed"
    assert make_button(text="A", custom="extra").model_extra["custom"] == "extra"


def test_invalid_buttons_preserve_validation_and_are_never_cached():
    _button_template.cache_clear()
    for _ in range(2):
        with pytest.raises(ValidationError) as expected:
            InlineKeyboardButton(text=42)
        with pytest.raises(ValidationError) as actual:
            make_button(text=42)
        assert actual.value.errors() == expected.value.errors()
    assert _button_template.cache_info().currsize == 0


@pytest.mark.parametrize("function,args", [
    (get_player_card_kb, (2544, True)),
    (get_player_card_kb, (2544, False, "pay_1610612738_2")),
    (get_back_to_card_kb, (2544, "tc601a5fba.s.2015.2.1")),
    (get_team_section_back_kb, (1610612738, "East", "2015-16", 2)),
])
def test_navigation_wire_and_fresh_rows_match_original(function, args):
    expected = function.__wrapped__(*args)
    first, second = function(*args), function(*args)
    assert first.model_dump() == second.model_dump() == expected.model_dump()
    first.inline_keyboard[0][0].text = "Changed"
    first.inline_keyboard[0][0].model_fields_set.clear()
    first.inline_keyboard[0].append(make_button(text="Extra", callback_data="menu"))
    first.model_fields_set.clear()
    assert second.model_dump() == function(*args).model_dump() == expected.model_dump()
    assert second.model_fields_set == expected.model_fields_set


def test_markup_key_contains_every_argument_and_its_type():
    calls = []

    @cache_markup
    def controls(value, *, text="A"):
        calls.append((type(value), value, text))
        return InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text=f"{type(value).__name__}:{text}", callback_data=str(value))]])

    assert controls(True).inline_keyboard[0][0].text == "bool:A"
    assert controls(1).inline_keyboard[0][0].text == "int:A"
    assert controls(1, text="B").inline_keyboard[0][0].text == "int:B"
    controls(True)
    assert len(calls) == 3


def test_markup_nested_state_and_bot_context_use_uncached_builder():
    calls = []

    @cache_markup
    def controls(kind):
        calls.append(kind)
        button = InlineKeyboardButton(text="A", web_app=WebAppInfo(url="https://example.invalid"))
        if kind == "bot":
            button = InlineKeyboardButton(text="A").as_(Bot("123456789:AA_PLACEHOLDER_TOKEN_SET_YOUR_KEY_IN_ENV"))
        return InlineKeyboardMarkup(inline_keyboard=[[button]])

    for kind in ("nested", "bot"):
        first, second = controls(kind), controls(kind)
        assert first is not second
    assert len(calls) == 4


def test_markup_nonprimitive_arguments_and_errors_are_not_cached():
    @cache_markup
    def controls(data):
        return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=data["text"])]])

    data = {"text": "A"}
    assert controls(data).inline_keyboard[0][0].text == "A"
    data["text"] = "B"
    assert controls(data).inline_keyboard[0][0].text == "B"
    with pytest.raises(TypeError):
        controls()


def test_template_caches_are_bounded():
    _button_template.cache_clear()
    for number in range(4100):
        make_button(text=str(number), callback_data="menu")
    assert _button_template.cache_info().currsize == 4096
    calls = []

    @cache_markup
    def controls(number):
        calls.append(number)
        return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=str(number))]])

    for number in range(257):
        controls(number)
    controls(0)
    assert calls.count(0) == 2
