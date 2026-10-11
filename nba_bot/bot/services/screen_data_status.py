"""Task-local read evidence for user-visible freshness; background jobs have no UI state."""
from contextvars import ContextVar
from datetime import datetime, timezone, timedelta

screen_reads: ContextVar[tuple] = ContextVar("screen_reads", default=())


def note_read(snapshot=None, *, stale=False, unavailable=False, queued=False,
              refresh_state=None, next_retry_at=None, error_code=None):
    screen_reads.set(screen_reads.get() + ((snapshot, stale, unavailable, queued,
                                          refresh_state, next_retry_at, error_code),))


def refresh_pending() -> bool:
    return any(len(read) > 4 and read[4] in ("pending", "running") for read in screen_reads.get())


def append_data_status(text: str, limit=4096) -> str:
    reads = screen_reads.get()
    snapshots = [r[0] for r in reads if r[0] is not None]
    lines = []
    if snapshots:
        stamp = min(s.fetched_at for s in snapshots).astimezone(timezone(timedelta(hours=3))).strftime("%d.%m.%Y %H:%M:%S МСК")
        if all(s.kind == "get_game_box_score" for s in snapshots):
            lines.append(f"Получено от источника: {stamp}")
            if any(s.payload.get("statistics_unchanged") for s in snapshots):
                lines.append("Источник вернул прежнюю статистику.")
        elif all(s.kind in ("get_scoreboard", "get_game_box_score") for s in snapshots):
            boards = [s for s in snapshots if s.kind == "get_scoreboard"]
            board_stamp = min(s.fetched_at for s in boards).astimezone(timezone(timedelta(hours=3))).strftime("%d.%m.%Y %H:%M:%S МСК")
            lines.append(f"Расписание получено: {board_stamp}")
            boxes = [s for s in snapshots if s.kind == "get_game_box_score"]
            if boxes and "Счёт получен:" not in text:
                box_stamp = min(s.fetched_at for s in boxes).astimezone(timezone(timedelta(hours=3))).strftime("%d.%m.%Y %H:%M:%S МСК")
                lines.append(f"Протокол получен: {box_stamp}")
        else:
            lines.append(f"Данные на {stamp}")
    queued = any(len(r)>3 and r[3] for r in reads)
    states = {r[4] for r in reads if len(r) > 4}
    if "running" in states:
        lines.append('⏳ Обновление выполняется.')
    elif queued:
        lines.append('⏳ Обновление в очереди.')
    if queued and snapshots:
        lines.append('Пока показан сохранённый снимок.')
    elif "backoff" in states:
        deadlines = [r[5] for r in reads if len(r) > 5 and r[4] == "backoff" and r[5]]
        if deadlines:
            seconds = max(1, int((min(deadlines) - datetime.now(timezone.utc)).total_seconds()))
            lines.append(f'⏳ Повторная попытка доступна через {seconds} с.')
    elif "failed" in states:
        lines.append('ℹ️ Последняя попытка обновления не удалась.')
    errors = {r[6] for r in reads if len(r) > 6 and r[6]}
    descriptions = {'source_http_403':'Источник отклонил обновление (HTTP 403).',
        'source_http_429':'Источник ограничил частоту обновлений (HTTP 429).',
        'ReadTimeout':'Источник не ответил вовремя.', 'TimeoutError':'Источник не ответил вовремя.',
        'SourceBackpressure':'Обновления приостановлены из-за ошибки источника.',
        'CircuitOpenError':'Повторные запросы приостановлены после ошибок источника.',
        'UnsynchronizedBoxScoreError':'Счёт и статистика игроков у источника ещё не согласованы. Сохранён предыдущий протокол.',
        'BoxScoreReferencePendingError':'Протокол ожидает обновления табло. Сохранён предыдущий снимок.',
        'less_complete_response':'Источник вернул неполный протокол. Сохранён предыдущий снимок.'}
    for description in dict.fromkeys(descriptions[code] for code in sorted(errors) if code in descriptions):
        lines.append('ℹ️ ' + description)
    footer = "\n" + "\n".join(lines) if lines else ""
    return text + footer if len(text + footer) <= limit else text
