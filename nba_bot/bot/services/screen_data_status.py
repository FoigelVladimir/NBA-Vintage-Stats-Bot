"""Task-local read evidence for user-visible freshness; background jobs have no UI state."""
from contextvars import ContextVar
from datetime import timezone

screen_reads: ContextVar[tuple] = ContextVar("screen_reads", default=())


def note_read(snapshot=None, *, stale=False, unavailable=False):
    screen_reads.set(screen_reads.get() + ((snapshot, stale, unavailable),))


def append_data_status(text: str, limit=4096) -> str:
    reads = screen_reads.get()
    snapshots = [s for s, _, _ in reads if s is not None]
    lines = []
    if snapshots:
        stamp = min(s.fetched_at for s in snapshots).astimezone(timezone.utc).strftime("%d.%m %H:%M UTC")
        lines.append(f"Данные на {stamp}")
    if any(stale for _, stale, _ in reads):
        lines.append("⚠️ Данные устарели; обновление в очереди.")
    if any(missing for _, _, missing in reads):
        lines.append("ℹ️ Часть данных пока недоступна; загрузка в очереди.")
    footer = "\n" + "\n".join(lines) if lines else ""
    return text + footer if len(text + footer) <= limit else text
