"""Shared checks run before SQL, queue admission, or transport work."""
from datetime import date
from functools import wraps
from inspect import signature
import re
from bot.security.errors import StatsServiceUnavailableError

SQLITE_MAX = 2**63 - 1


class InvalidRequest(StatsServiceUnavailableError, ValueError):
    """A controlled client error; never include the rejected value."""


def integer(value, *, minimum=1):
    if isinstance(value, str) and re.fullmatch(r'[0-9]{1,19}', value):
        value = int(value)
    if type(value) is not int or not minimum <= value <= SQLITE_MAX:
        raise InvalidRequest('Некорректный числовой параметр.')
    return value


def day(value):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', value):
        raise InvalidRequest('Дата должна иметь формат YYYY-MM-DD.')
    try:
        date.fromisoformat(value)
    except ValueError:
        raise InvalidRequest('Такой календарной даты не существует.') from None
    return value


def season(value):
    # Legacy historical readers also accepted the starting year and full year pair.
    if not isinstance(value, str):
        raise InvalidRequest('Некорректный сезон.')
    match = re.fullmatch(r'([0-9]{4})(?:-([0-9]{2}|[0-9]{4}))?', value.strip())
    if not match:
        raise InvalidRequest('Сезон должен иметь формат YYYY-YY.')
    start = int(match[1])
    end = match[2]
    if not 1 <= start < 9999 or (end is not None and int(end) != ((start + 1) % 100 if len(end) == 2 else start + 1)):
        raise InvalidRequest('Годы сезона должны быть последовательными.')
    return f'{start:04d}-{(start + 1) % 100:02d}'


def game(value):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9]{10}', value):
        raise InvalidRequest('Некорректный идентификатор матча.')
    return value


def choice(value, allowed):
    if value not in allowed:
        raise InvalidRequest('Недопустимый параметр запроса.')
    return value


# Exact argument contracts for the durable source registry. No arbitrary methods/kwargs.
PLAYER_OPERATIONS = {'get_player_bio', 'get_current_season_stats', 'get_career_stats',
                     'get_seasons_list', 'get_advanced_stats'}
SEASON_OPERATIONS = {'get_standings', 'get_playoffs_summary', 'get_historical_all_nba',
                    'get_all_star_game_summary', 'get_all_rookie_team',
                    'get_all_defensive_team', 'get_draft_history'}
CONTRACTS = {**{op: {'player_id'} for op in PLAYER_OPERATIONS},
             **{op: {'season'} for op in SEASON_OPERATIONS},
             'get_season_detail': {'player_id', 'season_id'},
             'get_game_log': {'player_id', 'limit', 'season', 'season_type'},
             'get_team_roster': {'team_id', 'season'},
             'get_team_stats': {'team_id', 'season'},
             'get_league_team_ratings': {'season', 'force_refresh'},
             'get_scoreboard': {'game_date'}, 'get_game_box_score': {'game_id'}}


def parameters(arguments):
    result = dict(arguments)
    for key, value in result.items():
        if key in ('player_id', 'team_id'):
            result[key] = integer(value)
        elif key in ('snapshot_id',):
            result[key] = integer(value, minimum=0) if value is not None else None
        elif key in ('season', 'season_id'):
            result[key] = season(value) if value is not None else None
        elif key in ('game_date', 'date_str'):
            result[key] = day(value) if value is not None else None
        elif key == 'game_id':
            result[key] = game(value)
        elif key == 'season_type':
            choice(value, {'Regular Season', 'Playoffs', 'Pre Season'})
        elif key == 'limit':
            result[key] = integer(value)
            if result[key] > 100:
                raise InvalidRequest('Слишком большой размер выборки.')
        elif key == 'force_refresh' and type(value) is not bool:
            raise InvalidRequest('Некорректный режим обновления.')
    return result


def job_arguments(operation, arguments):
    if operation not in CONTRACTS or not isinstance(arguments, dict) or set(arguments) != CONTRACTS[operation]:
        raise InvalidRequest('Некорректная операция или аргументы обновления.')
    result = parameters(arguments)
    # Optional values only exist on public methods; persisted jobs carry a resolved period/date.
    if any(value is None for value in result.values()):
        raise InvalidRequest('Не задан период обновления.')
    return result


def validated_request(method):
    """Validate public provider arguments before entering even cache/local fallback code."""
    sig = signature(method)
    @wraps(method)
    async def checked(*args, **kwargs):
        bound = sig.bind(*args, **kwargs)
        bound.apply_defaults()
        for name, value in bound.arguments.items():
            if value is None and name in {'season', 'season_id', 'game_date', 'date_str'} and sig.parameters[name].default is sig.empty:
                raise InvalidRequest('Не задан период запроса.')
        bound.arguments.update(parameters(bound.arguments))
        return await method(*bound.args, **bound.kwargs)
    return checked
