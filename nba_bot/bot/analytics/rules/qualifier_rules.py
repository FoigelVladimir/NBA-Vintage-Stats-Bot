"""Statistical qualification thresholds and criteria across historical NBA seasons."""
import math


class QualificationPolicy:
    """Calculates official qualification thresholds for NBA statistical leaderboards.

    Standard league rule requires a player to appear in at least 70% of their team's scheduled games.
    For an 82-game season, this translates to math.ceil(82 * 0.70) = 58 games.
    For shortened / lockout seasons, the threshold scales dynamically.
    """

    @staticmethod
    def min_games_for_qualification(scheduled_games: int) -> int:
        """Calculate minimum regular season games required to qualify for rate leaderboards.

        Args:
            scheduled_games: Total nominal scheduled games in the season (e.g. 82, 50, 66, 72).

        Returns:
            Minimum games required, computed as ceil(scheduled_games * 0.70).
        """
        if scheduled_games <= 0:
            return 1
        return math.ceil(scheduled_games * 0.70)

    @classmethod
    def qualifies_for_leaderboard(cls, games_played: int, scheduled_games: int = 82) -> bool:
        """Check whether a player qualifies for seasonal rate leaderboards.

        Args:
            games_played: Number of games played by the player.
            scheduled_games: Scheduled games in that season (default 82).

        Returns:
            True if player meets or exceeds 70% games threshold, False otherwise.
        """
        return games_played >= cls.min_games_for_qualification(scheduled_games)

    @classmethod
    def qualifies_for_cohort(
        cls,
        games_played: int,
        scheduled_games: int = 82,
        min_per_game: float = 0.0,
    ) -> bool:
        """Check whether a player qualifies for representative normalization cohort.

        A player qualifies if GP >= math.ceil(total_games * 0.70) or MIN >= 15.0.

        Args:
            games_played: Number of games played by the player.
            scheduled_games: Scheduled games in that season (default 82).
            min_per_game: Minutes per game.

        Returns:
            True if player satisfies either condition, False otherwise.
        """
        return cls.qualifies_for_leaderboard(games_played, scheduled_games) or (min_per_game >= 15.0)
