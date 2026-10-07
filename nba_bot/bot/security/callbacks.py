"""Semantic callback validation, including callbacks retained in old Telegram messages."""
from aiogram.filters.callback_data import CallbackData
from pydantic import model_validator
import re
from bot.security.validation import InvalidRequest, integer, season, day, game, choice

ACTIONS = {
    'pnav': {'card', 'current', 'career', 'seasons', 'season_detail', 'gamelog', 'advanced',
             'back_search', 'menu', 'ai_insight', 'ai_insights', 'ai_seasons',
             'ai_season_select', 'compare', 'glossary'},
    'cmp': {'start', 'pick', 'retry', 'cancel', 'career', 'season', 'modes', 'mode_select'},
    'team': {'hub', 'conf', 'card', 'roster', 'stats', 'standings', 'menu', 'fav_set', 'fav_remove', 'season_players'},
    'arch': {'global_menu', 'menu', 'decade', 'season', 'all_nba', 'all_star', 'standings', 'playoffs', 'all_rookie', 'all_defensive'},
    'boxscore': {'page', 'refresh'}, 'sb_nav': {'date', 'refresh', 'game', 'back'},
    'glos': {'list', 'detail', 'back_player'},
}
DECADES = {f'{year}s' for year in range(1940, 2030, 10)} | {'1950s & 40s'}


def back_context(value):
    """Validate embedded legacy navigation fields before rendering any screen."""
    if value in {'', 'search', 'roster'}:
        return
    if re.fullmatch(r'[0-9]+', value):
        integer(value)
        return
    value = value.replace('team_roster:', 'troster_').replace(':', '_')
    match = re.fullmatch(r'troster_([0-9]+)_(East|West)', value)
    if match:
        integer(match[1], minimum=0)  # Legacy placeholder resolved from the selected player.
        return
    match = re.fullmatch(r'boxscore_([0-9]{10})_(home|away)_([0-9]+)', value)
    if match:
        game(match[1]); integer(match[3])
        return
    match = re.fullmatch(r'ai_season_([0-9]+)_([0-9]{4}-[0-9]{2})', value)
    if match:
        integer(match[1]); season(match[2])
        return
    match = re.fullmatch(r'(?:allnba|all_nba|allstar|all_star|allrookie|all_rookie|alldef|alldefensive|all_defensive)_([0-9]{4}[-_][0-9]{2})(?:_(.+))?', value)
    if match:
        season(match[1].replace('_', '-'))
        if match[2]:
            choice(match[2], DECADES)
        return
    match = re.fullmatch(r'hist_roster_([0-9]+)_([0-9]{4}[-_][0-9]{2})(?:_(.+))?', value)
    if match:
        integer(match[1]); season(match[2].replace('_', '-'))
        if match[3]:
            choice(match[3], DECADES)
        return
    match = re.fullmatch(r'draft_([0-9]{4}[-_][0-9]{2})(?:_([0-9]+)_([0-9]+))?', value)
    if match:
        season(match[1].replace('_', '-'))
        if match[2]:
            integer(match[2]); integer(match[3])
        return
    raise InvalidRequest('Некорректный контекст кнопки.')


class ValidatedCallbackData(CallbackData, prefix='_validated'):
    @model_validator(mode='before')
    @classmethod
    def strict_numbers(cls, values):
        if isinstance(values, dict):
            for name in ('player_id', 'team_id', 'back_player_id', 'p1', 'p2', 'snapshot_id', 'page', 'round_num'):
                if values.get(name) is not None:
                    integer(values[name], minimum=0)
        return values

    @model_validator(mode='after')
    def validate_request(self):
        prefix = self.__prefix__
        fields = type(self).model_fields
        action = getattr(self, 'action', None)
        if 'back_to' in fields:
            back_context(self.back_to)
        if prefix in ACTIONS:
            choice(action, ACTIONS[prefix])
        for name in ('page', 'round_num'):
            if name in fields:
                integer(getattr(self, name))
        if 'snapshot_id' in fields:
            integer(self.snapshot_id, minimum=0)
        for name in ('season', 'season_id'):
            if name in fields and getattr(self, name) is not None:
                setattr(self, name, season(getattr(self, name)))
        if 'date_str' in fields:
            day(self.date_str)
        if 'game_id' in fields:
            value = self.game_id
            if value is not None or action == 'game':
                game(value)
        for name in ('conference', 'conf'):
            if name in fields and getattr(self, name) is not None:
                aliases = {'Eastern': 'East', 'Western': 'West', 'east': 'East', 'west': 'West'}
                setattr(self, name, aliases.get(getattr(self, name), getattr(self, name)))
                choice(getattr(self, name), {'East', 'West', 'default'} if name == 'conf' else {'East', 'West'})
        if 'team_side' in fields:
            choice(self.team_side, {'home', 'away'})
        if 'metric' in fields:
            choice(self.metric, {'ortg', 'drtg'})
        if 'round_filter' in fields:
            choice(self.round_filter, {'finals', 'conf_finals', 'semis', 'round1', 'tiebreaker', 'other', 'all'})
        if 'decade' in fields and self.decade is not None:
            choice(self.decade, DECADES)
        if prefix == 'pnav':
            integer(self.player_id, minimum=0 if action in {'menu', 'back_search', 'glossary'} else 1)
            if action in {'season_detail', 'ai_season_select'}:
                self.sub_key = season(self.sub_key)
            elif action == 'gamelog':
                choice(self.sub_key, {'', 'regular', 'playoffs', 'Regular Season', 'Playoffs'})
            elif self.sub_key:
                self.sub_key = season(self.sub_key)
        if prefix == 'cmp':
            integer(self.p1)
            integer(self.p2, minimum=1 if action in {'pick', 'career', 'season', 'modes', 'mode_select'} else 0)
            choice(self.mode, {'career', 'season'})
        if 'team_id' in fields:
            required = prefix != 'team' or action in {'card', 'roster', 'stats', 'fav_set', 'fav_remove', 'season_players'}
            if self.team_id is not None or required:
                integer(self.team_id, minimum=1 if required else 0)
        if prefix == 'arch':
            if action not in {'menu', 'global_menu', 'decade'} and self.season_id is None:
                raise InvalidRequest('Не задан сезон.')
            if action == 'decade' and self.decade is None:
                raise InvalidRequest('Не задана эпоха.')
        if prefix == 'glos':
            integer(self.back_player_id, minimum=1 if action == 'back_player' else 0)
            if action == 'detail':
                from bot.analytics.glossary import get_metric_explanation
                if get_metric_explanation(self.code) is None:
                    raise InvalidRequest('Неизвестная метрика.')
        return self


def validate_raw_callback(value):
    # Import lazily: keyboard models inherit the validator in this module.
    from bot.keyboards import player, team, archive, scoreboard, glossary
    models = {obj.__prefix__: obj for module in (player, team, archive, scoreboard, glossary)
              for obj in vars(module).values()
              if isinstance(obj, type) and issubclass(obj, ValidatedCallbackData) and obj is not ValidatedCallbackData}
    if not isinstance(value, str) or len(value.encode()) > 64:
        raise InvalidRequest('Некорректная кнопка.')
    if value in {'main_menu', 'nav:main_menu', 'to_main_menu', 'arch_main_menu', 'menu_home', 'noop', 'arch_noop'}:
        return
    if value.startswith('player_'):
        integer(value.removeprefix('player_'))
        return
    prefix = value.split(':', 1)[0]
    if prefix in models:
        models[prefix].unpack(value)
        return
    if value.startswith('glossary:'):
        from bot.analytics.glossary import get_metric_explanation
        parts = value.split(':', 2)
        if parts[1] == 'hub':
            if len(parts) == 3:
                back = parts[2]
                if back.startswith('ai_season_'):
                    pieces = back.removeprefix('ai_season_').split('_', 1)
                    integer(pieces[0])
                    if len(pieces) == 2:
                        season(pieces[1])
                elif back:
                    integer(back)
            return
        if get_metric_explanation(value.split(':', 1)[1]) is not None:
            return
    raise InvalidRequest('Неизвестная или устаревшая кнопка.')
