"""Task-local read evidence for user-visible freshness; background jobs have no UI state."""
from contextvars import ContextVar
from datetime import timezone

screen_reads: ContextVar[tuple] = ContextVar("screen_reads", default=())


def note_read(snapshot=None, *, stale=False, unavailable=False, refresh_denied=False):
    screen_reads.set(screen_reads.get() + ((snapshot, stale, unavailable, refresh_denied),))


def append_data_status(text: str, limit=4096) -> str:
    reads = screen_reads.get()
    snapshots = [s for s, *_ in reads if s is not None]
    denied = any(read[3] for read in reads)
    lines = []
    if snapshots:
        stamp = min(s.fetched_at for s in snapshots).astimezone(timezone.utc).strftime("%d.%m %H:%M UTC")
        lines.append(f"Данные на {stamp}")
    if any(read[1] for read in reads):
        lines.append("⚠️ Данные устарели." if denied else "⚠️ Данные устарели; обновление в очереди.")
    if any(read[2] for read in reads):
        lines.append("ℹ️ Часть данных пока недоступна; загрузка в очереди.")
    if denied:
        lines.append("⏳ Лимит обновлений или очередь заполнены. Повторите позже.")
    footer = "\n" + "\n".join(lines) if lines else ""
    return text + footer if len(text + footer) <= limit else text
