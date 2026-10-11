"""Explicit rating output for presentation tests, never a production benchmark."""
from unittest.mock import AsyncMock
from nba_model_lab.contracts import PlayerRatingDTO, SubMetricsDTO


def install_rating_view(monkeypatch, service, provider):
    async def rating(player_id, season=None, **kwargs):
        bio = await provider.get_player_bio(player_id)
        name = getattr(bio, "name", getattr(bio, "full_name", f"Player {player_id}"))
        pos = getattr(bio, "position", "F") or "F"
        return PlayerRatingDTO(
            player_id=player_id,
            player_name=name,
            season=season or "2024-25",
            position=pos,
            overall=80,
            metrics=SubMetricsDTO(scoring=80, playmaking=80, defense=80, rebounding=80, impact=80),
            era_badge="Test",
            tier_label="СТАРТЕР",
            games_played=70,
            qualification_met=True,
        )
    target = getattr(service, "rating_service", service)
    monkeypatch.setattr(target, "calculate_player_rating", AsyncMock(side_effect=rating))
