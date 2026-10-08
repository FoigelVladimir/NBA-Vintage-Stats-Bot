"""Task-local read evidence for user-visible freshness; background jobs have no UI state."""
from contextvars import ContextVar
from datetime import datetime, timezone, timedelta

screen_reads: ContextVar[tuple] = ContextVar("screen_reads", default=())


def note_read(snapshot=None, *, stale=False, unavailable=False, queued=False,
              refresh_state=None, next_retry_at=None):
    screen_reads.set(screen_reads.get() + ((snapshot, stale, unavailable, queued,
                                          refresh_state, next_retry_at),))


def append_data_status(text: str, limit=4096) -> str:
    reads = screen_reads.get()
    snapshots = [r[0] for r in reads if r[0] is not None]
    lines = []
    if snapshots:
        stamp = min(s.fetched_at for s in snapshots).astimezone(timezone(timedelta(hours=3))).strftime("%d.%m %H:%M:%S МСК")
        lines.append(f"Данные на {stamp}")
    queued = any(len(r)>3 and r[3] for r in reads)
    if any(r[1] for r in reads):
        lines.append('⚠️ Данные устарели.')
    if any(r[2] for r in reads):
        lines.append('ℹ️ Часть данных пока недоступна.')
    states = {r[4] for r in reads if len(r) > 4}
    if "running" in states:
        lines.append('⏳ Обновление выполняется.')
    elif queued:
        lines.append('⏳ Обновление в очереди.')
    elif "backoff" in states:
        deadlines = [r[5] for r in reads if len(r) > 5 and r[4] == "backoff" and r[5]]
        if deadlines:
            seconds = max(1, int((min(deadlines) - datetime.now(timezone.utc)).total_seconds()))
            lines.append(f'⏳ Повторная попытка доступна через {seconds} с.')
    elif "failed" in states:
        lines.append('ℹ️ Последняя попытка обновления не удалась.')
    footer = "\n" + "\n".join(lines) if lines else ""
    return text + footer if len(text + footer) <= limit else text
