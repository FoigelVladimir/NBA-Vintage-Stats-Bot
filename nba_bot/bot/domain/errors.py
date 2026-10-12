"""Errors shared by read ports and response parsers, without I/O."""


class StatsServiceUnavailableError(Exception):
    """Exception raised when stats provider fails due to rate-limiting, network timeout, or server error."""

    def __init__(
        self,
        message: str = "Сервер статистики NBA временно перегружен, попробуйте через пару минут.",
    ) -> None:
        super().__init__(message)
        self.user_friendly_message = message
