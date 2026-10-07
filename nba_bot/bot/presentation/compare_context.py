"""Compact, restart-safe comparison navigation; contains no user identifiers."""
def _base36(value):
    alphabet = '0123456789abcdefghijklmnopqrstuvwxyz'
    result = ''
    while value:
        value, digit = divmod(value, 36)
        result = alphabet[digit] + result
    return result or '0'


def pack_context(p1, p2, mode='career', season1=None, season2=None):
    def year(period):
        return _base36(int(period[:4]) + 1) if period and period[:4].isdigit() else '0'
    return '.'.join(('c', _base36(p1), _base36(p2), 's' if mode == 'season' else 'c',
                     year(season1), year(season2)))


def unpack_context(value):
    prefix, p1, p2, mode, y1, y2 = value.split('.')
    if prefix != 'c' or mode not in ('s', 'c'):
        raise ValueError('Invalid comparison context')
    def season(year):
        number = int(year, 36)
        if number == 0:
            return None
        if not 1947 <= number <= 2100:
            raise ValueError('Invalid comparison season')
        return f'{number-1}-{number%100:02d}'
    p1, p2 = int(p1, 36), int(p2, 36)
    if p1 <= 0 or p2 <= 0 or p1 == p2:
        raise ValueError('Invalid comparison players')
    return dict(p1_id=p1, p2_id=p2, compare_mode='season' if mode == 's' else 'career',
                season1=season(y1), season2=season(y2))
