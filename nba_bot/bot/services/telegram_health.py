"""Polling transport metadata without update contents or user identifiers."""

from datetime import datetime, timezone


class PollingHealth:
    def __init__(self) -> None:
        self.success_at: datetime | None = None
        self.error_at: datetime | None = None
        self.error: str | None = None

    def succeeded(self) -> None:
        self.success_at = datetime.now(timezone.utc)

    def failed(self, error: Exception) -> None:
        self.error_at = datetime.now(timezone.utc)
        self.error = type(error).__name__

    def snapshot(self, *, now: datetime | None = None) -> dict[str, bool | str | None]:
        now = now or datetime.now(timezone.utc)
        age = (now - self.success_at).total_seconds() if self.success_at else None
        conflict = (
            self.error == "TelegramConflictError"
            and self.error_at is not None
            and (self.success_at is None or self.error_at >= self.success_at)
        )
        return {
            "ready": age is not None and 0 <= age <= 180 and not conflict,
            "last_success_at": self.success_at.isoformat() if self.success_at else None,
            "last_error_at": self.error_at.isoformat() if self.error_at else None,
            "last_error": self.error,
        }


polling_health = PollingHealth()
