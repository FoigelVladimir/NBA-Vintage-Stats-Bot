"""Untrusted text stays literal at Telegram HTML boundaries."""
from html import escape, unescape
import re
from unittest.mock import AsyncMock, Mock

import pytest
from bot.handlers import common, compare
from bot.handlers.player import format_bio_summary
from bot.handlers.team import format_team_card_text
from bot.presentation.grid_formatter import format_head_to_head_screen, format_head_to_head_tables
from bot.schemas.stats import PlayerBioDTO
from bot.schemas.compare import HeadToHeadCompareDTO, PlayerCompareItemDTO
from bot.schemas.ml_features import AIAnalyticsPayloadDTO
from tests.conftest import create_mock_message


@pytest.mark.parametrize('query', ['<a href="https://example.com">Тестовая ссылка</a>', '<b>open', '<>&'])
@pytest.mark.parametrize('comparison', [False, True])
async def test_search_escapes_query(monkeypatch, query, comparison):
    search = Mock(players=[1], search=Mock(return_value=[]))
    monkeypatch.setattr(compare if comparison else common,
                        '_search_service' if comparison else 'player_search_service', search)
    message = create_mock_message(query)
    if comparison:
        await compare.handle_second_player_input(message, AsyncMock(get_data=AsyncMock(return_value={'player1_id': 1})))
    else:
        await common.handle_player_search_message(message)
    args, kwargs = message.answer.call_args
    text = args[0] if args else kwargs['text']
    assert escape(query) in text
    assert '<a href=' not in text
    search.search.assert_called_once()


@pytest.mark.parametrize('comparison', [False, True])
async def test_long_search_rejected_before_loading(monkeypatch, comparison):
    service = Mock(players=[], search=Mock(), load_from_repository=AsyncMock())
    monkeypatch.setattr(compare if comparison else common,
                        '_search_service' if comparison else 'player_search_service', service)
    message = create_mock_message('x' * 4096)
    if comparison:
        await compare.handle_second_player_input(message, AsyncMock(), player_repo=Mock())
    else:
        await common.handle_player_search_message(message, player_repo=Mock())
    service.search.assert_not_called()
    service.load_from_repository.assert_not_called()
    assert len(message.answer.call_args.args[0]) < 150


def test_external_bio_and_team_fields_are_literal():
    attack = '<b> A & B'
    bio = PlayerBioDTO(player_id=1, name=attack, position=attack,
                       photo_url="https://example.com/1.png", team_name=attack, height=attack, weight=attack, draft=attack)
    assert format_bio_summary(bio).count(escape(attack)) == 6
    text = format_team_card_text(attack, '<&>', 'East', attack, streak=attack, l10=attack, team_id=1)
    assert '<b> A & B' not in text
    assert escape(attack) in text


def test_comparison_escapes_after_column_alignment():
    comparison = HeadToHeadCompareDTO(
        llm_ai_verdict=AIAnalyticsPayloadDTO(player_id=1, season='Career'),
        player_1=PlayerCompareItemDTO(player_id=1, player_name='A <&>', pts=1),
        player_2=PlayerCompareItemDTO(player_id=2, player_name='B </pre>', pts=2))
    raw, _ = format_head_to_head_tables(comparison)
    text = format_head_to_head_screen(comparison)
    assert escape('A <&>') in text
    assert escape('B </pre>') in text
    tables = re.findall(r'<pre>(.*?)</pre>', text, re.S)
    assert raw in [unescape(table) for table in tables]
    assert all('<' not in table and '>' not in table for table in tables)


async def test_successful_search_keeps_button_labels_plain(monkeypatch):
    name = '<a href="https://example.com">Name</a>'
    service = Mock(players=[1], search=Mock(return_value=[{'id': 1, 'full_name': name, 'is_active': True}]))
    monkeypatch.setattr(common, 'player_search_service', service)
    message = create_mock_message('<>&')
    await common.handle_player_search_message(message)
    assert escape('<>&') in message.answer.call_args.args[0]
    buttons = message.answer.call_args.kwargs['reply_markup'].inline_keyboard
    assert name in buttons[0][0].text
    assert buttons[0][0].callback_data == 'pnav:1:card::1:'


async def test_provider_exception_details_never_reach_user(monkeypatch):
    from bot.services.base_stats_provider import StatsServiceUnavailableError
    analytics = Mock(build_compare_payload=AsyncMock(side_effect=StatsServiceUnavailableError('internal sentinel <b>trace')))
    monkeypatch.setattr(compare, '_analytics_service', analytics)
    message = create_mock_message('compare')
    await compare.render_and_send_comparison(message, 1, 2)
    assert 'internal sentinel' not in message.answer.call_args.kwargs['text']
    assert 'Попробуйте позже' in message.answer.call_args.kwargs['text']
