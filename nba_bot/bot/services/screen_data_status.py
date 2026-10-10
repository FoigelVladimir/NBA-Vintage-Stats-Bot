"""Task-local read evidence for user-visible freshness; background jobs have no UI state."""
from contextvars import ContextVar
from datetime import timezone

screen_reads: ContextVar[tuple] = ContextVar("screen_reads", default=())


def note_read(snapshot=None, *, stale=False, unavailable=False, queued=False):
    screen_reads.set(screen_reads.get() + ((snapshot, stale, unavailable, queued),))


def append_data_status(text: str, limit=4096) -> str:
    reads = screen_reads.get()
    snapshots = [r[0] for r in reads if r[0] is not None]
    lines = []
    if snapshots:
        stamp = min(s.fetched_at for s in snapshots).astimezone(timezone.utc).strftime("%d.%m %H:%M UTC")
        lines.append(f"Данные на {stamp}")
    queued = any(len(r)>3 and r[3] for r in reads)
    if any(r[1] for r in reads):
        lines.append('⚠️ Данные устарели.' + (' Обновление в очереди.' if queued else ''))
    if any(r[2] for r in reads):
        lines.append('ℹ️ Часть данных пока недоступна.' + (' Загрузка в очереди.' if queued else ''))
    footer = "\n" + "\n".join(lines) if lines else ""
    return text + footer if len(text + footer) <= limit else text
