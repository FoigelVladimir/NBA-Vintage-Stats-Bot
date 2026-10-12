"""Compatibility facade for domain-specific formatters."""

from bot.presentation.formatters.archive import (
    _resolve_draft_org as _resolve_draft_org,
)
from bot.presentation.formatters.archive import (
    format_all_star_summary_view as format_all_star_summary_view,
)
from bot.presentation.formatters.archive import (
    format_draft_page as format_draft_page,
)
from bot.presentation.formatters.archive import (
    format_playoffs_summary_view as format_playoffs_summary_view,
)
from bot.presentation.formatters.comparison import (
    _benchmark_rows as _benchmark_rows,
)
from bot.presentation.formatters.comparison import (
    _format_accolade_pair as _format_accolade_pair,
)
from bot.presentation.formatters.comparison import (
    _format_stat_pair as _format_stat_pair,
)
from bot.presentation.formatters.comparison import (
    _format_total_pair as _format_total_pair,
)
from bot.presentation.formatters.comparison import (
    _get_short_label as _get_short_label,
)
from bot.presentation.formatters.comparison import (
    format_comparison_accolades_table as format_comparison_accolades_table,
)
from bot.presentation.formatters.comparison import (
    format_comparison_cell as format_comparison_cell,
)
from bot.presentation.formatters.comparison import (
    format_comparison_impact_table as format_comparison_impact_table,
)
from bot.presentation.formatters.comparison import (
    format_comparison_stat_row as format_comparison_stat_row,
)
from bot.presentation.formatters.comparison import (
    format_comparison_table as format_comparison_table,
)
from bot.presentation.formatters.comparison import (
    format_comparison_totals_table as format_comparison_totals_table,
)
from bot.presentation.formatters.comparison import (
    format_head_to_head_grid as format_head_to_head_grid,
)
from bot.presentation.formatters.comparison import (
    format_head_to_head_screen as format_head_to_head_screen,
)
from bot.presentation.formatters.comparison import (
    format_head_to_head_tables as format_head_to_head_tables,
)
from bot.presentation.formatters.engine import (
    MAX_GRID_WIDTH as MAX_GRID_WIDTH,
)
from bot.presentation.formatters.engine import (
    format_game_log_header as format_game_log_header,
)
from bot.presentation.formatters.engine import (
    format_pct_val as format_pct_val,
)
from bot.presentation.formatters.engine import (
    format_plus_minus as format_plus_minus,
)
from bot.presentation.formatters.engine import (
    format_traded_team_label as format_traded_team_label,
)
from bot.presentation.formatters.engine import (
    format_weight as format_weight,
)
from bot.presentation.formatters.engine import (
    pad_cell as pad_cell,
)
from bot.presentation.formatters.engine import (
    render_bar as render_bar,
)
from bot.presentation.formatters.engine import (
    render_table as render_table,
)
from bot.presentation.formatters.engine import (
    visual_len as visual_len,
)
from bot.presentation.formatters.game import (
    format_box_score_page as format_box_score_page,
)
from bot.presentation.formatters.game import (
    format_game_linescore_table as format_game_linescore_table,
)
from bot.presentation.formatters.game import (
    format_live_scoreboard_header as format_live_scoreboard_header,
)
from bot.presentation.formatters.game import (
    format_scoreboard_view as format_scoreboard_view,
)
from bot.presentation.formatters.standings import (
    format_standings_grid as format_standings_grid,
)
from bot.presentation.formatters.standings import (
    format_standings_table as format_standings_table,
)
from bot.presentation.formatters.team import (
    format_team_preseason_metrics_stub as format_team_preseason_metrics_stub,
)
from bot.presentation.formatters.team import (
    format_team_ratings_preseason_stub as format_team_ratings_preseason_stub,
)
from bot.presentation.formatters.team import (
    format_team_ratings_table as format_team_ratings_table,
)
