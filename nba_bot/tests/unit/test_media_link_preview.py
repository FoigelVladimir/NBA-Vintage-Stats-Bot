"""Unit tests for Zero-Payload CDN Link Previews for Players and Teams (Sprint 7.3 Block 5)."""
import pytest
from unittest.mock import AsyncMock, MagicMock

from bot.handlers import player as player_module
from bot.handlers.player import send_player_card
from bot.presentation.media_preview import (
    ZERO_WIDTH_SPACE,
    build_player_headshot_url,
    build_team_logo_url,
    build_zero_payload_preview,
    get_link_preview_options,
)
from tests.conftest import MockStatsProvider


@pytest.fixture(autouse=True)
def setup_mock_stats():
    """Inject MockStatsProvider into player handler to prevent network requests."""
    orig = player_module.stats_provider
    player_module.stats_provider = MockStatsProvider()
    yield
    player_module.stats_provider = orig


def test_player_headshot_cdn_url_format():
    """Verify player headshot CDN URL matches official NBA high-resolution 1040x760 pattern."""
    url = build_player_headshot_url(2544)
    assert url == "https://cdn.nba.com/headshots/nba/latest/1040x760/2544.png"

    curry_url = build_player_headshot_url(201939)
    assert curry_url == "https://cdn.nba.com/headshots/nba/latest/1040x760/201939.png"


def test_team_logo_cdn_url_format():
    """Verify team logo CDN URL matches official NBA primary L-size logo pattern."""
    url = build_team_logo_url(1610612738)
    assert url == "https://cdn.nba.com/logos/nba/1610612738/primary/L/logo.png"

    lal_url = build_team_logo_url(1610612747)
    assert lal_url == "https://cdn.nba.com/logos/nba/1610612747/primary/L/logo.png"


def test_zero_payload_preview_hidden_anchor_tag():
    """Verify build_zero_payload_preview embeds zero-width character &#8203; in anchor tag."""
    prefix, opts = build_zero_payload_preview(2544, is_player=True)
    assert prefix == f'<a href="https://cdn.nba.com/headshots/nba/latest/1040x760/2544.png">{ZERO_WIDTH_SPACE}</a>'
    assert opts.url == "https://cdn.nba.com/headshots/nba/latest/1040x760/2544.png"


def test_zero_payload_preview_team_logo_prefix():
    """Verify build_zero_payload_preview formats team logo correctly when is_player is False."""
    prefix, opts = build_zero_payload_preview(1610612747, is_player=False)
    assert prefix == f'<a href="https://cdn.nba.com/logos/nba/1610612747/primary/L/logo.png">{ZERO_WIDTH_SPACE}</a>'
    assert opts.url == "https://cdn.nba.com/logos/nba/1610612747/primary/L/logo.png"


def test_link_preview_options_attributes():
    """Verify LinkPreviewOptions has is_disabled=False, prefer_large_media=True, show_above_text=True."""
    media_url = "https://cdn.nba.com/logos/nba/1610612738/primary/L/logo.png"
    options = get_link_preview_options(media_url)

    assert options.is_disabled is False
    assert options.url == media_url
    assert options.prefer_large_media is True
    assert options.show_above_text is True


def test_zero_payload_preview_string_url_input():
    """Verify build_zero_payload_preview directly accepts arbitrary string URL."""
    custom_url = "https://cdn.nba.com/headshots/nba/latest/1040x760/999999.png"
    prefix, opts = build_zero_payload_preview(custom_url)

    assert prefix == f'<a href="{custom_url}">{ZERO_WIDTH_SPACE}</a>'
    assert opts.url == custom_url
    assert opts.prefer_large_media is True
    assert opts.show_above_text is True


@pytest.mark.asyncio
async def test_send_player_card_uses_link_preview_and_no_send_photo():
    """Verify send_player_card uses answer(..., link_preview_options=...) with hidden zero-width prefix."""
    message = MagicMock()
    message.answer = AsyncMock()
    message.answer_photo = AsyncMock()

    await send_player_card(message, player_id=2544, is_edit=False)

    # Must NOT call heavy send_photo / answer_photo
    message.answer_photo.assert_not_called()

    # Must call answer with text containing prefix and link_preview_options
    message.answer.assert_called_once()
    kwargs = message.answer.call_args.kwargs
    assert f'<a href="https://cdn.nba.com/headshots/nba/latest/1040x760/2544.png">{ZERO_WIDTH_SPACE}</a>' in kwargs["text"]
    assert kwargs.get("link_preview_options") is not None
    assert kwargs["link_preview_options"].url == "https://cdn.nba.com/headshots/nba/latest/1040x760/2544.png"
