"""Zero-Payload link preview helper for NBA CDN player headshots and team logos."""
from typing import Optional, Union
from aiogram.types import LinkPreviewOptions

ZERO_WIDTH_SPACE = "&#8203;"
PLAYER_HEADSHOT_CDN_URL = "https://cdn.nba.com/headshots/nba/latest/1040x760/{player_id}.png"
TEAM_LOGO_CDN_URL = "https://cdn.nba.com/logos/nba/{team_id}/primary/L/logo.png"


def build_player_headshot_url(player_id: int) -> str:
    """Build official high-resolution CDN URL for NBA player headshot."""
    return PLAYER_HEADSHOT_CDN_URL.format(player_id=player_id)


def build_team_logo_url(team_id: int) -> str:
    """Build official primary CDN URL for NBA team logo."""
    return TEAM_LOGO_CDN_URL.format(team_id=team_id)


def get_link_preview_options(media_url: str) -> LinkPreviewOptions:
    """Construct LinkPreviewOptions configured to render large media above message text without server I/O."""
    return LinkPreviewOptions(
        is_disabled=False,
        url=media_url,
        prefer_large_media=True,
        show_above_text=True,
    )


def build_zero_payload_preview(
    media: Union[str, int],
    is_player: bool = True,
) -> tuple[str, LinkPreviewOptions]:
    """Build zero-width hidden anchor prefix and LinkPreviewOptions for zero-payload CDN previews.

    Args:
        media: Either a direct CDN URL string or an integer ID (player_id or team_id).
        is_player: If media is an int, True indicates player_id, False indicates team_id.

    Returns:
        tuple[str, LinkPreviewOptions]: (hidden_anchor_tag, link_preview_options)
    """
    if isinstance(media, int):
        media_url = build_player_headshot_url(media) if is_player else build_team_logo_url(media)
    else:
        media_url = str(media)
    prefix = f'<a href="{media_url}">{ZERO_WIDTH_SPACE}</a>'
    options = get_link_preview_options(media_url)
    return prefix, options
