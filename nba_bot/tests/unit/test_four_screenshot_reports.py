"""General regressions for period reports, era messages, standings and navigation."""
from bot.analytics.metric_availability import availability, MetricAvailability
from bot.players.handlers import format_full_season_detail, season_report_pages
from bot.teams.handlers import format_team_stats_text
from bot.players.keyboards import get_season_detail_kb, PlayerNavCallback
from bot.glossary.keyboards import get_glossary_overview_kb
from bot.teams.keyboards import get_team_section_back_kb, TeamNavCallback
from bot.presentation.grid_formatter import format_standings_table
from bot.schemas.stats import PlayerBioDTO, PlayerSeasonStatsDTO, PlayerAdvancedStatsDTO
from bot.schemas.team import TeamAdvancedStatsDTO


def test_full_season_keeps_basic_and_archive_advanced():
    bio = PlayerBioDTO(player_id=23, name='Player', photo_url='https://example.test/p.png')
    season = PlayerSeasonStatsDTO(season='2024-25', gp=70, pts_per_game=24.4,
        reb_per_game=7.8, ast_per_game=8.2, fgm_per_game=9.3, fga_per_game=18.1,
        ftm_per_game=3.7, fta_per_game=4.7)
    advanced = PlayerAdvancedStatsDTO(season='2024-25', archive_metrics={'PER': 23.5, 'BPM': 5.2})
    text = format_full_season_detail(bio, season, advanced)
    assert '7.8' in text and '8.2' in text and '23.500' in text and '5.200' in text
    wrong_period = advanced.model_copy(update={'season': '2023-24'})
    assert '23.500' not in format_full_season_detail(bio, season, wrong_period)


def test_era_gap_is_distinct_from_missing_and_explicit_value():
    assert availability('blk_per_game', '1946-47', None) == MetricAvailability.NOT_RECORDED
    assert availability('blk_per_game', '2024-25', None) == MetricAvailability.MISSING
    assert availability('blk_per_game', '1946-47', 1.0) == MetricAvailability.AVAILABLE
    text = format_team_stats_text('Club', TeamAdvancedStatsDTO(
        team_id=1, team_name='Club', season='1946-47', is_preseason_empty=True), '1946-47')
    assert 'ретроспективных' in text
    assert 'после старта' not in text and 'Предсезонка' not in text


def test_unknown_ranks_have_row_numbers_without_mutation():
    rows = [dict(rank=None, team=code, w_l='20-10', win_pct=2/3, gb=None, streak=None)
            for code in ('AAA', 'BBB', 'CCC')]
    grid = format_standings_table(rows)
    assert '№' in grid
    for number, code in enumerate(('AAA', 'BBB', 'CCC'), 1):
        assert f'{number:>2} {code}' in grid
    assert all(row['rank'] is None for row in rows)


def test_section_back_preserves_season_list_page_and_old_callback():
    keyboard = get_team_section_back_kb(1610612747, 'West', '2024-25', 3)
    callbacks = [TeamNavCallback.unpack(button.callback_data)
                 for row in keyboard.inline_keyboard for button in row]
    assert [(cb.action, cb.page) for cb in callbacks] == [('seasons', 3), ('card', 1), ('menu', 1)]
    old = TeamNavCallback(action='card', team_id=1610612747).pack().rsplit(':', 1)[0]
    assert TeamNavCallback.unpack(old).origin_page == 0


def test_report_pagination_and_glossary_return_period_page():
    pages = season_report_pages('\n'.join('<b>metric</b>: 1.0' for _ in range(500)))
    assert len(pages) > 1 and all(len(page) <= 3500 for page in pages)
    keyboard = get_season_detail_kb(23, '2024-25', 2, 3)
    help_button = next(button for row in keyboard.inline_keyboard for button in row
                       if button.callback_data.startswith('glossary:hub:'))
    context = help_button.callback_data.removeprefix('glossary:hub:')
    back = get_glossary_overview_kb(back_to=context).inline_keyboard[-1][0]
    callback = PlayerNavCallback.unpack(back.callback_data)
    assert callback.player_id == 23 and callback.sub_key == '2024-25' and callback.page == 2


def test_glossary_defines_comparison_and_archive_abbreviations():
    from bot.analytics.glossary import get_metric_explanation
    for code in ('PTS','REB','AST','STL','BLK','TOV','FG%','3P%','FT%',
                 'USG%','TS%','eFG%','GmSc','AST/TO','3PAr','FTr','Stocks','+/-',
                 'On/Off Diff','PER','ORB%','DRB%','TRB%','AST%','STL%','BLK%',
                 'TOV%','OWS','DWS','WS','WS/48','OBPM','DBPM','BPM','VORP'):
        explanation = get_metric_explanation(code)
        assert explanation and explanation.formula and explanation.short_desc
    keyboard = get_glossary_overview_kb(back_to='s.2544.2024.2')
    buttons = [button for row in keyboard.inline_keyboard for button in row]
    assert len(buttons) < 100
    assert all(len(button.callback_data.encode('utf-8')) <= 64 for button in buttons)


async def test_season_glossary_return_retains_team_origin():
    from aiogram.fsm.context import FSMContext
    from aiogram.fsm.storage.memory import MemoryStorage
    from aiogram.fsm.storage.base import StorageKey
    import bot.players.handlers as handler
    from tests.conftest import MockStatsProvider, create_mock_callback, create_mock_message
    previous = handler.stats_provider
    handler.set_stats_provider(MockStatsProvider())
    storage = MemoryStorage()
    state = FSMContext(storage=storage, key=StorageKey(bot_id=1, chat_id=2, user_id=3))
    origin = 'tc6000000b.s.2024.2.3'
    message = create_mock_message('placeholder')
    try:
        original = PlayerNavCallback(player_id=2544, action='season_detail', sub_key='2024-25', back_to=origin)
        await handler.handle_player_nav_callback(create_mock_callback(original.pack(), message=message), original, state=state)
        returned = original.model_copy(update={'back_to': ''})
        await handler.handle_player_nav_callback(create_mock_callback(returned.pack(), message=message), returned, state=state)
        keyboard = message.edit_text.call_args.kwargs['reply_markup']
        card = next(button for row in keyboard.inline_keyboard for button in row
                    if 'карточку игрока' in button.text)
        assert PlayerNavCallback.unpack(card.callback_data).back_to == origin
    finally:
        handler.set_stats_provider(previous)
        await storage.close()
