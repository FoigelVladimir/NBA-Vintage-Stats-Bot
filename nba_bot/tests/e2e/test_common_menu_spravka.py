"""End-to-End (E2E) tests for the updated '💡 Справка по статам' button and glossary hub navigation."""
import pytest

from bot.glossary.handlers import (
    format_glossary_hub,
    handle_glossary_callback,
    handle_glossary_command,
)
from bot.keyboards.common import get_main_keyboard
from bot.glossary.keyboards import GlossaryNavCallback
from tests.conftest import create_mock_callback, create_mock_message


def test_reply_keyboard_has_spravka_po_statam_and_no_old_button():
    """Verify that get_main_keyboard contains '💡 Справка по статам' and removes old glossary label."""
    kb = get_main_keyboard()
    all_texts = [btn.text for row in kb.keyboard for btn in row]

    assert "💡 Справка по статам" in all_texts
    assert "📚 База знаний / Глоссарий" not in all_texts
    assert "Глоссарий" not in all_texts


@pytest.mark.asyncio
async def test_message_spravka_po_statam_triggers_glossary_hub():
    """Verify that sending '💡 Справка по статам' opens the metrics glossary hub."""
    msg = create_mock_message("💡 Справка по статам")
    await handle_glossary_command(msg)

    assert msg.answer.called
    call_kwargs = msg.answer.call_args[1] if msg.answer.call_args[1] else {}
    call_args = msg.answer.call_args[0] if msg.answer.call_args[0] else ()
    text = call_args[0] if call_args else call_kwargs.get("text", "")

    assert "💡 <b>Справка по статам: Разбор баскетбольных терминов и метрик</b>" in text
    assert "Официальные стандарты NBA и Basketball-Reference" in text
    assert "reply_markup" in call_kwargs or len(call_args) > 1


@pytest.mark.asyncio
async def test_message_legacy_and_command_still_work():
    """Verify backward compatibility: legacy text and /glossary command open the hub."""
    # 1. /glossary command
    msg_cmd = create_mock_message("/glossary")
    await handle_glossary_command(msg_cmd)
    assert msg_cmd.answer.called
    text_cmd = msg_cmd.answer.call_args[0][0] if msg_cmd.answer.call_args[0] else msg_cmd.answer.call_args[1].get("text", "")
    assert "💡 <b>Справка по статам: Разбор баскетбольных терминов и метрик</b>" in text_cmd

    # 2. Legacy button text
    msg_legacy = create_mock_message("📚 База знаний / Глоссарий")
    await handle_glossary_command(msg_legacy)
    assert msg_legacy.answer.called
    text_legacy = msg_legacy.answer.call_args[0][0] if msg_legacy.answer.call_args[0] else msg_legacy.answer.call_args[1].get("text", "")
    assert "💡 <b>Справка по статам: Разбор баскетбольных терминов и метрик</b>" in text_legacy


@pytest.mark.asyncio
async def test_e2e_glossary_category_and_metric_detail_flow():
    """Verify navigation from glossary hub into metric details and back."""
    # Detail click on TS%
    cb_data_detail = GlossaryNavCallback(action="detail", code="TS%")
    cb_detail = create_mock_callback(cb_data_detail.pack())

    await handle_glossary_callback(cb_detail, cb_data_detail)

    assert cb_detail.answer.called
    edit_mock = cb_detail.message.edit_text if cb_detail.message.edit_text.called else cb_detail.message.edit_caption
    assert edit_mock.called
    detail_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args[0][0]
    assert "True Shooting Percentage" in detail_text
    assert "Формула расчета" in detail_text

    # Back to list
    cb_data_list = GlossaryNavCallback(action="list")
    cb_list = create_mock_callback(cb_data_list.pack())

    await handle_glossary_callback(cb_list, cb_data_list)
    assert cb_list.answer.called
    edit_list = cb_list.message.edit_text if cb_list.message.edit_text.called else cb_list.message.edit_caption
    assert edit_list.called
    overview_text = edit_list.call_args.kwargs.get("text") or edit_list.call_args[0][0]
    assert "💡 <b>Справка по статам: Разбор баскетбольных терминов и метрик</b>" in overview_text
