"""Task-local read evidence for user-visible freshness; background jobs have no UI state."""
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone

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
        def observed_at(snapshot):
            raw = getattr(snapshot, 'payload', {}).get('statistics_observed_at')
            if isinstance(raw, str):
                try:
                    stamp = datetime.fromisoformat(raw.replace('Z', '+00:00'))
                    if stamp.tzinfo is not None:
                        return min(stamp, snapshot.fetched_at)
                except ValueError:
                    pass
            return snapshot.fetched_at
        stamp = min(observed_at(s) for s in snapshots).astimezone(timezone(timedelta(hours=3))).strftime("%d.%m.%Y %H:%M:%S МСК")
        label = f"Данные на {stamp}"
        if label not in text:
            lines.append(label)
    footer = "\n" + "\n".join(lines) if lines else ""
    return text + footer if len(text + footer) <= limit else text
